from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.db.session import get_db

router = APIRouter()

@router.get("/heatmap")
def heatmap(start: str = Query(None), end: str = Query(None), db: Session = Depends(get_db)):
    # Placeholder: return empty heatmap structure — implement aggregation later
    return {"start": start, "end": end, "heatmap": []}
