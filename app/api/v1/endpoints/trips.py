from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List
from app.schemas.trip import Trip as TripSchema
from app.db.session import get_db
from app.models.trip import Trip

router = APIRouter()

@router.get("", response_model=List[TripSchema])
def list_trips(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return db.query(Trip).offset(skip).limit(limit).all()
