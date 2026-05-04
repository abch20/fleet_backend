from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List
from app.schemas.sensor import Sensor as SensorSchema
from app.db.session import get_db
from app.models.sensor import Sensor

router = APIRouter()

@router.get("", response_model=List[SensorSchema])
def list_sensors(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return db.query(Sensor).offset(skip).limit(limit).all()
