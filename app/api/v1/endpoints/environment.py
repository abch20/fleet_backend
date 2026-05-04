from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List
from app.schemas.environment import Environment as EnvironmentSchema
from app.db.session import get_db
from app.models.environment import Environment

router = APIRouter()

@router.get("", response_model=List[EnvironmentSchema])
def list_environment(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return db.query(Environment).offset(skip).limit(limit).all()
