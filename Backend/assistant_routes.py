
import logging
import traceback

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database import SessionLocal
from assistant_service import ask_dukaaniq


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/assistant",
    tags=["DukaanIQ Assistant"]
)


class AssistantQuestion(BaseModel):
    question: str = Field(
        min_length=2,
        max_length=2000
    )


def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


@router.post("/ask")
def ask_assistant(
    request: AssistantQuestion,
    db: Session = Depends(get_db)
):
    try:
        question = request.question.strip()

        if not question:
            raise HTTPException(
                status_code=400,
                detail="Please enter a question."
            )

        result = ask_dukaaniq(
            db=db,
            question=question
        )

        return result

    except HTTPException:
        raise

    except Exception as error:
        logger.error(
            "DUKAANIQ ASSISTANT ERROR:\n%s",
            traceback.format_exc()
        )

        # Temporary debugging response.
        raise HTTPException(
            status_code=500,
            detail=f"Assistant error: {type(error).__name__}: {str(error)}"
        )
