from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.services.rag_service import explain_trip

router = APIRouter()

@router.get("/explain/{trip_id}")
def explain_trip_endpoint(trip_id: int, db: Session = Depends(get_db)):
    explanation = explain_trip(db, trip_id)
    if explanation is None:
        raise HTTPException(status_code=404, detail="Trip not found")
    return {"trip_id": trip_id, "explanation": explanation}
