
import logging
import traceback
from uuid import uuid4

from fastapi import APIRouter, UploadFile, File, Form, HTTPException

from pdf_processor import extract_pdf_content
from upload_service import build_document_preview


# =====================================================
# CONFIGURATION
# =====================================================

router = APIRouter(
    prefix="/uploads",
    tags=["PDF Uploads"]
)

logger = logging.getLogger("dukaaniq.uploads")

PENDING_UPLOADS = {}

MAX_FILE_SIZE = 10 * 1024 * 1024


# =====================================================
# PDF UPLOAD AND EXTRACTION
# =====================================================

@router.post("/pdf")
async def upload_pdf(
    file: UploadFile = File(...),
    document_type: str = Form("auto")
):

    # Validate document type
    if document_type not in ["auto", "purchase", "sales"]:
        raise HTTPException(
            status_code=400,
            detail="Invalid document type."
        )

    # Validate file extension
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported."
        )

    # Validate content type
    if file.content_type not in [
        "application/pdf",
        "application/octet-stream"
    ]:
        raise HTTPException(
            status_code=400,
            detail="Invalid PDF content type."
        )

    # Read file
    try:
        file_bytes = await file.read()

        if not file_bytes:
            raise HTTPException(
                status_code=400,
                detail="The uploaded PDF is empty."
            )

        if len(file_bytes) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="PDF exceeds the 10 MB upload limit."
            )

        if not file_bytes.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=400,
                detail="The uploaded file is not a valid PDF."
            )

    except HTTPException:
        raise

    except Exception as error:
        logger.exception("PDF file reading failed")

        raise HTTPException(
            status_code=500,
            detail=f"File reading failed: {type(error).__name__}"
        )

    # Extract PDF content
    try:
        extracted = extract_pdf_content(file_bytes)

        if not extracted:
            raise ValueError("PDF extraction returned empty content.")

        if not isinstance(extracted, dict):
            raise ValueError("Invalid PDF extraction response.")

    except Exception as error:
        logger.exception("PDF TEXT EXTRACTION FAILED")

        raise HTTPException(
            status_code=500,
            detail=f"PDF extraction failed: {type(error).__name__}: {str(error)}"
        )

    # Run LLM-based extraction
    try:
        requested_type = (
            None if document_type == "auto"
            else document_type
        )

        preview = build_document_preview(
            extracted=extracted,
            requested_type=requested_type
        )

    except Exception as error:
        logger.exception("LLM DOCUMENT EXTRACTION FAILED")

        raise HTTPException(
            status_code=500,
            detail=f"AI extraction failed: {type(error).__name__}: {str(error)}"
        )

    # Store pending upload
    try:
        upload_id = str(uuid4())

        PENDING_UPLOADS[upload_id] = {
            "filename": file.filename,
            "preview": preview
        }

        return {
            "success": True,
            "message": "PDF processed. Review the preview before confirming.",
            "upload_id": upload_id,
            "filename": file.filename,
            "preview": preview,
            "page_count": extracted.get("page_count", 0),
            "extraction_message": "PDF extracted successfully."
        }

    except Exception as error:
        logger.exception("PENDING UPLOAD STORAGE FAILED")

        raise HTTPException(
            status_code=500,
            detail=f"Preview storage failed: {type(error).__name__}: {str(error)}"
        )


# =====================================================
# GET PENDING UPLOAD
# =====================================================

@router.get("/pending/{upload_id}")
def get_pending_upload(upload_id: str):

    upload = PENDING_UPLOADS.get(upload_id)

    if not upload:
        raise HTTPException(
            status_code=404,
            detail="Pending upload not found or expired."
        )

    return {
        "success": True,
        "upload_id": upload_id,
        "filename": upload["filename"],
        "preview": upload["preview"]
    }


# =====================================================
# CANCEL PENDING UPLOAD
# =====================================================

@router.delete("/pending/{upload_id}")
def cancel_pending_upload(upload_id: str):

    if upload_id not in PENDING_UPLOADS:
        raise HTTPException(
            status_code=404,
            detail="Pending upload not found or already cancelled."
        )

    del PENDING_UPLOADS[upload_id]

    return {
        "success": True,
        "message": "Pending upload cancelled successfully."
    }
