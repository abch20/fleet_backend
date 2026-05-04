from fastapi import FastAPI
from app.api.v1.router import api_router
from app.core.config import settings

app = FastAPI(title="Fleet Backend")

app.include_router(api_router, prefix="/api/v1")

@app.get("/")
def read_root():
    return {"message": "Fleet Backend API"}

@app.on_event("startup")
def on_startup():
    # Create tables on startup (development convenience)
    from app.db.session import Base, engine
    Base.metadata.create_all(bind=engine)
