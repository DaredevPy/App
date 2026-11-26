from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.deps import AdminContext, get_current_admin

router = APIRouter(prefix="/admin", tags=["admin"])


class PingResponse(BaseModel):
    pong: bool
    role: str


@router.get("/ping", response_model=PingResponse)
def ping(context: AdminContext = Depends(get_current_admin)) -> PingResponse:
    return PingResponse(pong=True, role=context.user.role.name)


@router.post("/ping", response_model=PingResponse)
def ping_write(context: AdminContext = Depends(get_current_admin)) -> PingResponse:
    return PingResponse(pong=True, role=context.user.role.name)
