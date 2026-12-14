
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import SessionLocal
from recommendation_service import get_recommendations

router = APIRouter(
    prefix="/recommendations",
    tags=["AI Recommendations"],
)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/")
def recommendations(db: Session = Depends(get_db)):
    return get_recommendations(db)
