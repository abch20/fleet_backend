from fastapi import APIRouter
from app.api.v1.endpoints import (
	auth,
	users,
	vehicles,
	sensors,
	trips,
	environment,
	dss,
	ingest,
	models,
	rag,
	optimize,
	mapmatch,
	analytics,
)

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(vehicles.router, prefix="/vehicles", tags=["vehicles"])
api_router.include_router(sensors.router, prefix="/sensors", tags=["sensors"])
api_router.include_router(trips.router, prefix="/trips", tags=["trips"])
api_router.include_router(environment.router, prefix="/environment", tags=["environment"])
api_router.include_router(dss.router, prefix="/dss", tags=["dss"])

# PFE-specific extensions
api_router.include_router(ingest.router, prefix="/ingest", tags=["ingest"])
api_router.include_router(models.router, prefix="/models", tags=["models"])
api_router.include_router(rag.router, prefix="/rag", tags=["rag"])
api_router.include_router(optimize.router, prefix="/optimize", tags=["optimize"])
api_router.include_router(mapmatch.router, prefix="/mapmatch", tags=["mapmatch"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["analytics"])
