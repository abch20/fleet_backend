from fastapi import APIRouter, Depends, HTTPException
from typing import List
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.schemas.sensor import SensorBase, Sensor as SensorSchema
from app.schemas.trip import TripBase, Trip as TripSchema
from app.schemas.environment import EnvironmentBase, Environment as EnvironmentSchema
from app.models.sensor import Sensor
from app.models.trip import Trip
from app.models.environment import Environment

router = APIRouter()

@router.post("/sensors", response_model=List[SensorSchema])
def ingest_sensors(items: List[SensorBase], db: Session = Depends(get_db)):
    if not items:
        raise HTTPException(status_code=400, detail="No sensors provided")
    objs = [Sensor(vehicle_id=item.vehicle_id, type=item.type, value=item.value, timestamp=item.timestamp) for item in items]
    db.add_all(objs)
    db.commit()
    for o in objs:
        db.refresh(o)
    return objs


@router.post("/trips", response_model=List[TripSchema])
def ingest_trips(items: List[TripBase], db: Session = Depends(get_db)):
    if not items:
        raise HTTPException(status_code=400, detail="No trips provided")
    objs = [Trip(vehicle_id=item.vehicle_id, start_time=item.start_time, end_time=item.end_time, distance_m=item.distance_m) for item in items]
    db.add_all(objs)
    db.commit()
    for o in objs:
        db.refresh(o)
    return objs


@router.post("/environment", response_model=List[EnvironmentSchema])
def ingest_environment(items: List[EnvironmentBase], db: Session = Depends(get_db)):
    if not items:
        raise HTTPException(status_code=400, detail="No environment entries provided")
    objs = [Environment(trip_id=item.trip_id, temperature_c=item.temperature_c, humidity=item.humidity, recorded_at=item.recorded_at) for item in items]
    db.add_all(objs)
    db.commit()
    for o in objs:
        db.refresh(o)
    return objs
