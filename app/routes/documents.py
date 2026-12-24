
import hashlib
import logging
from io import BytesIO

from fastapi import APIRouter, UploadFile, File, HTTPException
from pypdf import PdfReader

from app.core.database import get_database_connection
from app.services.chunking import split_pages
from app.services.embeddings import generate_embeddings
from app.services.vector_store import save_document_chunks

router = APIRouter()

MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_FILES = 10
logger = logging.getLogger(__name__)


# ==========================================
# CHECK WHETHER DOCUMENT NAME ALREADY EXISTS
# ==========================================

def document_exists(filename):
    with get_database_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT EXISTS (
                    SELECT 1
                    FROM document_chunks
                    WHERE document_name = %s
                )
                """,
                (filename,)
            )

            exists = cursor.fetchone()[0]

    print(
        f"DUPLICATE CHECK: filename={filename!r}, exists={exists}"
    )

    return exists


# ==========================================
# CHECK WHETHER FILE HASH ALREADY EXISTS
# ==========================================

def document_hash_exists(file_hash):
    with get_database_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT EXISTS (
                    SELECT 1
                    FROM document_chunks
                    WHERE file_hash = %s
                )
                """,
                (file_hash,)
            )

            exists = cursor.fetchone()[0]

    print(
        f"HASH CHECK: file_hash={file_hash}, exists={exists}"
    )

    return exists


# ==========================================
# PROCESS PDF
# ==========================================

def process_pdf(filename, content, file_hash):

    reader = PdfReader(BytesIO(content))

    if reader.is_encrypted:
        raise ValueError("Encrypted PDFs are not supported.")

    pages = [
        page.extract_text(extraction_mode="layout") or ""
        for page in reader.pages
    ]

    if not any(page.strip() for page in pages):
        raise ValueError("No readable text found in PDF.")

    chunks = split_pages(pages)

    if not chunks:
        raise ValueError("No usable text chunks found in PDF.")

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
        file_hash
    )

    return {
        "filename": filename,
        "pages": len(reader.pages),
        "total_chunks": len(chunks),
        "saved_chunks": saved_chunks,
        "file_hash": file_hash,
        "status": "success"
    }


# ==========================================
# UPLOAD MULTIPLE PDF DOCUMENTS
# ==========================================

@router.post("/documents/upload")
async def upload_documents(files: list[UploadFile] = File(...)):

    if len(files) > MAX_FILES:
        for file in files:
            await file.close()
        raise HTTPException(status_code=422, detail="Upload at most 10 files per request.")

    results = []

    for file in files:

        filename = file.filename or "Unknown file"

        try:

            # Validate file extension
            if not filename.lower().endswith(".pdf"):
                raise ValueError("Only PDF files are supported.")

            # Read file with size limit
            content = await file.read(MAX_FILE_SIZE + 1)

            if len(content) > MAX_FILE_SIZE:
                raise ValueError("File exceeds the 10 MB limit.")

            if not content:
                raise ValueError("The uploaded file is empty.")

            if not content.lstrip().startswith(b"%PDF-"):
                raise ValueError("The uploaded file is not a valid PDF.")

            # Generate SHA-256 fingerprint
            file_hash = hashlib.sha256(content).hexdigest()

            # Check duplicate filename
            if document_exists(filename):
                raise ValueError(
                    "A document with this filename already exists. "
                    "Delete the existing document before uploading it again."
                )

            # Check duplicate file content
            if document_hash_exists(file_hash):
                raise ValueError(
                    "This PDF has already been uploaded, "
                    "even if its filename is different."
                )

            # Process and store PDF
            result = process_pdf(
                filename,
                content,
                file_hash
            )

            results.append(result)

        except ValueError as error:
            results.append({
                "filename": filename,
                "status": "failed",
                "error": str(error)
            })

        except Exception:
            logger.exception("PDF processing failed")
            results.append({
                "filename": filename,
                "status": "failed",
                "error": "Could not process this PDF. Check the file and local services."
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


# ==========================================
# LIST ALL UPLOADED DOCUMENTS
# ==========================================

@router.get("/documents")
def list_documents():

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
                GROUP BY document_name
                ORDER BY MAX(created_at) DESC
                """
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


# ==========================================
# DELETE DOCUMENT
# ==========================================

@router.delete("/documents/{filename}")
def delete_document(filename: str):

    with get_database_connection() as connection:
        with connection.cursor() as cursor:

            cursor.execute(
                """
                DELETE FROM document_chunks
                WHERE document_name = %s
                """,
                (filename,)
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
