from typing import Dict, Any


def optimize_route(origin: Dict[str, float], destination: Dict[str, float], criteria: Dict[str, Any]) -> Dict:
    # Try to use the SAD functions implementation (OSMnx/NetworkX based). Fall back to a simple midpoint path.
    try:
        from app.services.sad_functions import compare_route_alternatives
        alts = compare_route_alternatives(origin, destination, n=3)
        return {"alternatives": alts, "criteria": criteria}
    except Exception:
        midpoint = {"lat": (origin["lat"] + destination["lat"]) / 2, "lon": (origin["lon"] + destination["lon"]) / 2}
        path = [origin, midpoint, destination]
        distance_m = int(((abs(origin["lat"] - destination["lat"]) + abs(origin["lon"] - destination["lon"])) * 111000))
        estimated_risk = 0.2
        return {"path": path, "distance_m": distance_m, "estimated_risk": estimated_risk, "criteria": criteria}
