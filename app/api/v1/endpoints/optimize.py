from fastapi import APIRouter
from pydantic import BaseModel
from typing import Dict, Any, Optional
from app.services.optimize_service import optimize_route

class RouteRequest(BaseModel):
    origin: Dict[str, float]
    destination: Dict[str, float]
    criteria: Optional[Dict[str, Any]] = None

router = APIRouter()

@router.post("/route")
def optimize_route_endpoint(req: RouteRequest):
    result = optimize_route(req.origin, req.destination, req.criteria or {})
    return result
