from fastapi import APIRouter, Depends
from pydantic import BaseModel
from typing import Optional
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.services.modeling import start_training, get_job_status, predict_trip

class TrainRequest(BaseModel):
    model_name: str = "risk_model"
    epochs: Optional[int] = 5

class PredictRequest(BaseModel):
    trip_id: Optional[int] = None

router = APIRouter()

@router.post("/train")
def train_model(req: TrainRequest):
    job_id = start_training(req.model_name, epochs=req.epochs)
    return {"job_id": job_id}


@router.get("/status/{job_id}")
def model_status(job_id: str):
    return get_job_status(job_id)


@router.post("/predict")
def model_predict(req: PredictRequest, db: Session = Depends(get_db)):
    score = predict_trip(db, trip_id=req.trip_id)
    return {"risk_score": score}
