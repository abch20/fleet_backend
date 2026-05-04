from typing import List, Tuple, Optional
from fastapi import APIRouter, Body
from app.services.sad_functions import map_match_trace

router = APIRouter()

@router.post("/", tags=["mapmatch"])
def match_trace(points: List[Tuple[float, float, Optional[str]]] = Body(...)):
    # Accept list of (lat, lon, iso_timestamp?)
    # Convert iso_timestamp strings to None or leave as-is; map_match_trace accepts optional datetime
    # For simplicity we pass through the tuples; map_match_trace will validate.
    result = map_match_trace(points)
    return result
