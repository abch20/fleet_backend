from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List
from app.schemas.vehicle import VehicleCreate, Vehicle as VehicleSchema
from app.db.session import get_db
from app.models.vehicle import Vehicle

router = APIRouter()

@router.post("", response_model=VehicleSchema)
def create_vehicle(v: VehicleCreate, db: Session = Depends(get_db)):
    vehicle = Vehicle(vin=v.vin, name=v.name, owner_id=v.owner_id)
    db.add(vehicle)
    db.commit()
    db.refresh(vehicle)
    return vehicle

@router.get("", response_model=List[VehicleSchema])
def list_vehicles(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return db.query(Vehicle).offset(skip).limit(limit).all()
