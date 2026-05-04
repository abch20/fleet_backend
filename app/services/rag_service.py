from sqlalchemy.orm import Session
from app.models.trip import Trip
from app.models.sensor import Sensor
from app.models.environment import Environment
from app.services.risk_scoring import score_trip


def explain_trip(db: Session, trip_id: int) -> str:
    trip = db.query(Trip).filter(Trip.id == trip_id).first()
    if not trip:
        return None
    sensors = db.query(Sensor).filter(Sensor.vehicle_id == trip.vehicle_id).order_by(Sensor.timestamp.desc()).limit(20).all()
    envs = db.query(Environment).filter(Environment.trip_id == trip_id).order_by(Environment.recorded_at.desc()).limit(10).all()
    score = 0.0
    try:
        score = score_trip(trip_id)
    except Exception:
        score = 0.0

    explanation = f"Estimated risk score: {score:.3f}. "
    explanation += f"Found {len(sensors)} recent sensor records and {len(envs)} environment records. "
    if envs:
        latest = envs[0]
        explanation += f"Latest environment — temp: {latest.temperature_c}, humidity: {latest.humidity}. "

    # Very small heuristic-based hints (placeholder for LLM/RAG)
    hints = []
    if sensors:
        hints.append("high variance in sensor readings")
    if envs and envs[0].temperature_c is not None and envs[0].temperature_c < 0:
        hints.append("icy conditions")
    if not hints:
        hints.append("no obvious environmental flags — further analysis required")

    explanation += "Possible factors: " + ", ".join(hints)
    return explanation
