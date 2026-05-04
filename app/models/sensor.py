from sqlalchemy import Column, Integer, String, DateTime
from sqlalchemy.sql import func
from app.db.session import Base


class Sensor(Base):
    __tablename__ = "sensors"
    id = Column(Integer, primary_key=True, index=True)
    vehicle_id = Column(Integer, nullable=False)
    type = Column(String, nullable=False)
    value = Column(String, nullable=True)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
