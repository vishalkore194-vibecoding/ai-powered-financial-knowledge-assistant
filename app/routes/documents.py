
from io import BytesIO

from fastapi import APIRouter, UploadFile, File, HTTPException
from pypdf import PdfReader

from app.services.chunking import split_text
from app.services.embeddings import generate_embeddings


router = APIRouter()

MAX_FILE_SIZE = 10 * 1024 * 1024


@router.post("/documents/upload")
async def upload_document(file: UploadFile = File(...)):

    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported."
        )

    content = await file.read(MAX_FILE_SIZE + 1)

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File exceeds the 10 MB limit."
        )

    try:
        reader = PdfReader(BytesIO(content))

        if reader.is_encrypted:
            raise HTTPException(
                status_code=400,
                detail="Encrypted PDFs are not supported."
            )

        extracted_text = "\n".join(
            page.extract_text() or ""
            for page in reader.pages
        )

        if not extracted_text.strip():
            raise HTTPException(
                status_code=400,
                detail="No readable text found in PDF."
            )

        # Step 1: Split extracted text into chunks
        chunks = split_text(extracted_text)

        # Step 2: Generate AI embeddings for each chunk
        embeddings = generate_embeddings(chunks)

        # Step 3: Return processing information
        return {
            "filename": file.filename,
            "pages": len(reader.pages),
            "characters_extracted": len(extracted_text),
            "total_chunks": len(chunks),
            "total_embeddings": len(embeddings),
            "embedding_dimensions": (
                len(embeddings[0]) if embeddings else 0
            ),
            "chunks_preview": chunks[:3],
            "status": "success"
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Unable to process this PDF."
        )
