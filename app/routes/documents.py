
import hashlib
from fastapi import Request
from app.core.rate_limiter import limit_user
import logging
from io import BytesIO

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    HTTPException,
    Depends
)

from pypdf import PdfReader
from pypdf.errors import PdfReadError
from starlette.concurrency import run_in_threadpool

from app.core.database import get_database_connection
from app.core.security import get_current_user
from app.services.chunking import split_pages
from app.services.embeddings import generate_embeddings
from app.services.vector_store import save_document_chunks


router = APIRouter()

logger = logging.getLogger(__name__)

MAX_FILE_SIZE = 10 * 1024 * 1024


def document_exists(filename, user_id):
    with get_database_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT EXISTS (
                    SELECT 1
                    FROM document_chunks
                    WHERE document_name = %s
                    AND user_id = %s
                )
                """,
                (filename, user_id)
            )

            return cursor.fetchone()[0]


def document_hash_exists(file_hash, user_id):
    with get_database_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT EXISTS (
                    SELECT 1
                    FROM document_chunks
                    WHERE file_hash = %s
                    AND user_id = %s
                )
                """,
                (file_hash, user_id)
            )

            return cursor.fetchone()[0]


def process_pdf(filename, content, file_hash, user_id):
    reader = PdfReader(BytesIO(content))

    if reader.is_encrypted:
        raise ValueError(
            "Encrypted PDFs are not supported."
        )

    pages = [
        page.extract_text(extraction_mode="layout") or ""
        for page in reader.pages
    ]

    if not any(page.strip() for page in pages):
        raise ValueError(
            "No readable text found in PDF."
        )

    chunks = split_pages(pages)

    if not chunks:
        raise ValueError(
            "No usable text chunks found in PDF."
        )

    chunk_texts = [
        item["chunk_text"] for item in chunks
    ]

    page_numbers = [
        item["page_number"] for item in chunks
    ]

    embeddings = generate_embeddings(chunk_texts)

    saved_chunks = save_document_chunks(
        filename,
        chunk_texts,
        embeddings,
        page_numbers,
        file_hash,
        user_id
    )

    return {
        "filename": filename,
        "pages": len(reader.pages),
        "total_chunks": len(chunks),
        "saved_chunks": saved_chunks,
        "file_hash": file_hash,
        "status": "success"
    }


@router.post("/documents/upload")
async def upload_documents(
    http_request: Request,
    files: list[UploadFile] = File(...),
    current_user=Depends(get_current_user)
):
    limit_user(http_request, 'upload', current_user['id'], 5)

    results = []

    user_id = current_user["id"]

    for file in files:

        filename = file.filename or "Unknown file"

        try:
            if not filename.lower().endswith(".pdf"):
                raise ValueError(
                    "Only PDF files are supported."
                )

            content = await file.read(
                MAX_FILE_SIZE + 1
            )

            if len(content) > MAX_FILE_SIZE:
                raise ValueError(
                    "File exceeds the 10 MB limit."
                )

            if not content:
                raise ValueError(
                    "The uploaded file is empty."
                )

            file_hash = hashlib.sha256(
                content
            ).hexdigest()

            if await run_in_threadpool(
                document_exists,
                filename,
                user_id
            ):
                raise ValueError(
                    "A document with this filename already exists."
                )

            if await run_in_threadpool(
                document_hash_exists,
                file_hash,
                user_id
            ):
                raise ValueError(
                    "This PDF has already been uploaded, "
                    "even if its filename is different."
                )

            result = await run_in_threadpool(
                process_pdf,
                filename,
                content,
                file_hash,
                user_id
            )

            results.append(result)

        except PdfReadError:
            results.append({
                "filename": filename,
                "status": "failed",
                "error": "Invalid or corrupted PDF."
            })

        except ValueError as error:
            allowed_errors = (
                "Only PDF files are supported.",
                "File exceeds the 10 MB limit.",
                "The uploaded file is empty.",
                "A document with this filename already exists.",
                "This PDF has already been uploaded, even if its filename is different.",
                "Encrypted PDFs are not supported.",
                "No readable text found in PDF.",
                "No usable text chunks found in PDF."
            )

            message = str(error)

            if message not in allowed_errors:
                logger.exception("PDF validation failed")
                message = "Unable to process this PDF."

            results.append({
                "filename": filename,
                "status": "failed",
                "error": message
            })

        except Exception:
            logger.exception("Document upload failed")

            results.append({
                "filename": filename,
                "status": "failed",
                "error": "Unable to process this PDF."
            })

        finally:
            await file.close()

    successful = sum(
        1 for item in results
        if item["status"] == "success"
    )

    return {
        "total_files": len(files),
        "successful": successful,
        "failed": len(files) - successful,
        "results": results
    }


@router.get("/documents")
def list_documents(
    http_request: Request,
    current_user=Depends(get_current_user)
):
    limit_user(http_request, 'list_documents', current_user['id'], 30)

    user_id = current_user["id"]

    with get_database_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    document_name,
                    COUNT(*) AS total_chunks,
                    COUNT(DISTINCT page_number) AS pages_indexed,
                    MAX(created_at) AS last_uploaded
                FROM document_chunks
                WHERE user_id = %s
                GROUP BY document_name
                ORDER BY MAX(created_at) DESC
                """,
                (user_id,)
            )

            rows = cursor.fetchall()

    return {
        "total_documents": len(rows),
        "documents": [
            {
                "filename": row[0],
                "total_chunks": row[1],
                "pages_indexed": row[2],
                "last_uploaded": row[3]
            }
            for row in rows
        ]
    }


@router.delete("/documents/{filename}")
def delete_document(
    filename: str,
    http_request: Request,
    current_user=Depends(get_current_user)
):
    limit_user(http_request, 'delete_document', current_user['id'], 10)

    user_id = current_user["id"]

    with get_database_connection() as connection:
        with connection.cursor() as cursor:

            cursor.execute(
                """
                SELECT pg_advisory_xact_lock(
                    hashtextextended(%s, 0)
                )
                """,
                (f"user:{user_id}:filename:{filename}",)
            )

            cursor.execute(
                """
                DELETE FROM document_chunks
                WHERE document_name = %s
                AND user_id = %s
                """,
                (filename, user_id)
            )

            deleted_chunks = cursor.rowcount

    if deleted_chunks == 0:
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    return {
        "status": "success",
        "message": f"{filename} deleted successfully.",
        "deleted_chunks": deleted_chunks
    }
