from fastapi import APIRouter, Depends, HTTPException
from typing import List
from sqlalchemy.orm import Session
from app.services.risk_scoring import score_trip
from app.services.rag_service import explain_trip
from app.db.session import get_db

router = APIRouter()

@router.get("/score/{trip_id}")
def dss_score(trip_id: int):
    return {"trip_id": trip_id, "risk_score": score_trip(trip_id)}


@router.post("/score/batch")
def dss_score_batch(trip_ids: List[int]):
    results = []
    for tid in trip_ids:
        results.append({"trip_id": tid, "risk_score": score_trip(tid)})
    return results


@router.get("/explain/{trip_id}")
def dss_explain(trip_id: int, db: Session = Depends(get_db)):
    explanation = explain_trip(db, trip_id)
    if explanation is None:
        raise HTTPException(status_code=404, detail="Trip not found")
    return {"trip_id": trip_id, "explanation": explanation}
