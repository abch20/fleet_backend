from pydantic import BaseModel
from typing import Optional, List
from uuid import UUID
from datetime import datetime


class TripStart(BaseModel):
    vehicle_id: UUID
    start_lat: Optional[float] = None
    start_lng: Optional[float] = None


class TripEnd(BaseModel):
    end_lat: Optional[float] = None
    end_lng: Optional[float] = None


class TripOut(BaseModel):
    id: UUID
    vehicle_id: UUID
    driver_id: UUID
    status: str                         # ACTIVE | COMPLETED | INTERRUPTED
    started_at: datetime
    ended_at: Optional[datetime]
    distance_km: Optional[float]
    duration_minutes: Optional[float]
    avg_speed_kmh: Optional[float]
    max_speed_kmh: Optional[float]
    start_lat: Optional[float]
    start_lng: Optional[float]
    end_lat: Optional[float]
    end_lng: Optional[float]
    # DSS output fields
    risk_score: Optional[float]         # 0.0 to 1.0 — from GNN model
    risk_level: Optional[str]           # LOW | MEDIUM | HIGH | CRITICAL
    risk_explanation: Optional[str]     # LLM/RAG natural language output
    # Behavioural counters
    hard_brake_count: int
    sharp_turn_count: int
    speeding_count: int
    sudden_accel_count: int
    model_config = {"from_attributes": True}


# ── GPS Trace ─────────────────────────────────────────────────────────────────

class TracePointCreate(BaseModel):
    lat: float
    lng: float
    speed_kmh: Optional[float] = None
    heading_deg: Optional[float] = None  # 0–360 compass bearing
    altitude_m: Optional[float] = None
    accuracy_m: Optional[float] = None   # GPS signal accuracy
    recorded_at: Optional[datetime] = None


class TraceBulkCreate(BaseModel):
    points: List[TracePointCreate]       # bulk push every few seconds


class TracePointOut(BaseModel):
    id: UUID
    trip_id: UUID
    lat: float
    lng: float
    speed_kmh: Optional[float]
    heading_deg: Optional[float]
    altitude_m: Optional[float]
    recorded_at: datetime
    model_config = {"from_attributes": True}


# ── Driver Events ─────────────────────────────────────────────────────────────

class DriverEventCreate(BaseModel):
    # event_type: HARD_BRAKE | SHARP_TURN | SPEEDING
    #             SUDDEN_ACCEL | PHONE_USAGE | FATIGUE
    event_type: str
    severity: Optional[float] = None         # 0.0 to 1.0
    lat: Optional[float] = None
    lng: Optional[float] = None
    speed_at_event_kmh: Optional[float] = None
    details: Optional[str] = None


class DriverEventOut(BaseModel):
    id: UUID
    trip_id: UUID
    event_type: str
    severity: Optional[float]
    lat: Optional[float]
    lng: Optional[float]
    speed_at_event_kmh: Optional[float]
    details: Optional[str]
    occurred_at: datetime
    model_config = {"from_attributes": True}