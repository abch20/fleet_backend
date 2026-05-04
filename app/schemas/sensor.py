from pydantic import BaseModel
from typing import Optional, List
from uuid import UUID
from datetime import datetime


class SensorCreate(BaseModel):
    # sensor_type: speed | fuel_level | brake_pressure | gas_level
    #              engine_temp | rpm | acceleration | gyroscope
    sensor_type: str
    unit: str           # km/h | % | bar | ppm | °C | rpm | m/s²
    hardware_id: Optional[str] = None  # physical device ID from partner hardware


class SensorOut(BaseModel):
    id: UUID
    vehicle_id: UUID
    sensor_type: str
    unit: str
    hardware_id: Optional[str]
    is_active: str
    created_at: datetime
    model_config = {"from_attributes": True}


class ReadingCreate(BaseModel):
    value: float
    trip_id: Optional[UUID] = None      # link reading to an active trip


class ReadingBulkCreate(BaseModel):
    readings: List[ReadingCreate]       # batch push from device


class ReadingOut(BaseModel):
    id: UUID
    sensor_id: UUID
    trip_id: Optional[UUID]
    value: float
    recorded_at: datetime
    model_config = {"from_attributes": True}