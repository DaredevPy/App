import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class UserInfo(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: str


class LoginResponse(BaseModel):
    user: UserInfo


class SessionInfo(BaseModel):
    expires_at: datetime
    idle_timeout_minutes: int


class MeResponse(BaseModel):
    user: UserInfo
    session: SessionInfo


class LogoutResponse(BaseModel):
    logged_out: bool
