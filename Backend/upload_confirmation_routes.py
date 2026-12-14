
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import SessionLocal
from upload_confirmation import confirm_upload
from upload_schemas import ConfirmUploadRequest


router = APIRouter(
    prefix="/uploads",
    tags=["PDF Upload Confirmation"]
)


# Database connection dependency
def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


# Confirm an uploaded and reviewed document
@router.post("/confirm/{upload_id}")
def confirm_uploaded_document(
    upload_id: str,
    request: ConfirmUploadRequest,
    db: Session = Depends(get_db),
):
    try:
        # Convert the validated Pydantic request into Python data.
        corrected_preview = request.model_dump(mode="python")

        # Save the corrected invoice and update inventory.
        result = confirm_upload(
            db=db,
            upload_id=upload_id,
            corrected_preview=corrected_preview,
        )

        # Return an appropriate error if confirmation fails.
        if not result["success"]:
            raise HTTPException(
                status_code=400,
                detail=result["message"],
            )

        return result

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Unexpected confirmation error: {str(error)}",
        )
