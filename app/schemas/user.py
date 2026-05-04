from pydantic import BaseModel, EmailStr
from typing import Optional
from uuid import UUID
from datetime import datetime


class CompanyOut(BaseModel):
    id: UUID
    name: str
    model_config = {"from_attributes": True}


class RegisterIn(BaseModel):
    email: EmailStr
    password: str
    full_name: str
    phone: Optional[str] = None
    license_number: Optional[str] = None  # driver's license
    company_name: str                      # creates company if not exists
    role: Optional[str] = "driver"        # admin | driver


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    id: UUID
    email: str
    full_name: str
    phone: Optional[str]
    role: str                   # admin | driver
    is_active: bool
    license_number: Optional[str]
    company_id: UUID
    created_at: datetime
    model_config = {"from_attributes": True}


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    license_number: Optional[str] = None
    is_active: Optional[bool] = None
    role: Optional[str] = None