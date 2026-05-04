from pydantic import BaseModel
from typing import Optional
from uuid import UUID
from datetime import datetime


# ── Weather ───────────────────────────────────────────────────────────────────

class WeatherSnapshotCreate(BaseModel):
    trip_id: UUID
    lat: float
    lng: float
    temperature_c: Optional[float] = None
    humidity_pct: Optional[float] = None
    wind_speed_kmh: Optional[float] = None
    visibility_km: Optional[float] = None
    precipitation_mm: Optional[float] = None
    # condition: CLEAR | RAIN | HEAVY_RAIN | FOG | SNOW | ICE | STORM
    condition: Optional[str] = None
    # road_condition: DRY | WET | ICY | FLOODED
    road_condition: Optional[str] = None


class WeatherSnapshotOut(WeatherSnapshotCreate):
    id: UUID
    recorded_at: datetime
    model_config = {"from_attributes": True}


# ── Road Segment (Digital Twin layer) ────────────────────────────────────────

class RoadSegmentCreate(BaseModel):
    start_lat: float
    start_lng: float
    end_lat: float
    end_lng: float
    road_name: Optional[str] = None
    # road_type: highway | urban | rural | boulevard
    road_type: Optional[str] = None
    speed_limit_kmh: Optional[float] = None
    num_lanes: Optional[int] = None
    # intersection_type: NONE | TRAFFIC_LIGHT | ROUNDABOUT | STOP_SIGN | COMPLEX
    intersection_type: Optional[str] = "NONE"
    accident_count_total: Optional[int] = 0
    accident_count_last_year: Optional[int] = 0
    avg_daily_traffic: Optional[int] = None
    base_risk_score: Optional[float] = 0.0  # pre-computed from historical data


class RoadSegmentOut(RoadSegmentCreate):
    id: UUID
    created_at: datetime
    model_config = {"from_attributes": True}


# ── Traffic ───────────────────────────────────────────────────────────────────

class TrafficReadingCreate(BaseModel):
    # congestion_level: FREE | MODERATE | HEAVY | STANDSTILL
    congestion_level: str
    vehicle_count: Optional[int] = None
    avg_speed_kmh: Optional[float] = None


class TrafficReadingOut(TrafficReadingCreate):
    id: UUID
    segment_id: UUID
    recorded_at: datetime
    model_config = {"from_attributes": True}


# ── Accident Records (GNN training data) ─────────────────────────────────────

class AccidentRecordCreate(BaseModel):
    segment_id: Optional[UUID] = None
    lat: float
    lng: float
    # severity: MINOR | MODERATE | SEVERE | FATAL
    severity: Optional[str] = None
    num_vehicles: Optional[int] = None
    num_injuries: Optional[int] = 0
    num_fatalities: Optional[int] = 0
    weather_condition: Optional[str] = None
    road_condition: Optional[str] = None
    # time_of_day: MORNING | AFTERNOON | EVENING | NIGHT
    time_of_day: Optional[str] = None
    # primary_cause: SPEEDING | DISTRACTION | WEATHER | MECHANICAL | UNKNOWN
    primary_cause: Optional[str] = None
    occurred_at: datetime


class AccidentRecordOut(AccidentRecordCreate):
    id: UUID
    created_at: datetime
    model_config = {"from_attributes": True}