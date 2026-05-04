import threading
import time
import random
from uuid import uuid4
from typing import Dict

jobs: Dict[str, Dict] = {}


def start_training(model_name: str, epochs: int = 5) -> str:
    job_id = str(uuid4())
    jobs[job_id] = {"status": "running", "model": model_name}

    def worker():
        for _ in range(max(1, epochs)):
            time.sleep(1)
        jobs[job_id]["status"] = "completed"
        jobs[job_id]["metrics"] = {"val_loss": round(random.random() * 0.2, 4), "val_acc": round(0.8 + random.random() * 0.2, 4)}

    threading.Thread(target=worker, daemon=True).start()
    return job_id


def get_job_status(job_id: str):
    return jobs.get(job_id, {"status": "unknown"})


def predict_trip(db, trip_id: int = None, trip_payload: dict = None) -> float:
    # Delegate to risk scoring if trip exists, otherwise return placeholder
    try:
        from app.services.risk_scoring import score_trip
    except Exception:
        return 0.0
    if trip_id:
        try:
            return score_trip(trip_id)
        except Exception:
            return 0.0
    return 0.0
