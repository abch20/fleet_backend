from pydantic import BaseModel
from typing import Optional
from uuid import UUID
from datetime import datetime


class VehicleCreate(BaseModel):
    plate: str
    brand: Optional[str] = None
    model: Optional[str] = None
    year: Optional[int] = None
    fuel_type: Optional[str] = None     # diesel | essence | electric
    vehicle_type: Optional[str] = None  # truck | car | bus | moto


class VehicleUpdate(BaseModel):
    brand: Optional[str] = None
    model: Optional[str] = None
    year: Optional[int] = None
    fuel_type: Optional[str] = None
    vehicle_type: Optional[str] = None


class LocationUpdate(BaseModel):
    lat: float
    lng: float
    speed_kmh: Optional[float] = None


class VehicleOut(BaseModel):
    id: UUID
    plate: str
    brand: Optional[str]
    model: Optional[str]
    year: Optional[int]
    fuel_type: Optional[str]
    vehicle_type: Optional[str]
    last_lat: Optional[float]
    last_lng: Optional[float]
    last_speed_kmh: Optional[float]
    last_seen: Optional[datetime]
    active_driver_id: Optional[UUID]  # who is currently driving
    company_id: UUID
    created_at: datetime
    model_config = {"from_attributes": True}


class VehicleMapPosition(BaseModel):
    """Lightweight schema for the map launch screen."""
    id: UUID
    plate: str
    last_lat: Optional[float]
    last_lng: Optional[float]
    last_speed_kmh: Optional[float]
    last_seen: Optional[datetime]
    active_driver_id: Optional[UUID]
    model_config = {"from_attributes": True}