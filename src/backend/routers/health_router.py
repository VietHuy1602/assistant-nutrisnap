"""
src/backend/routers/health_router.py
Đồng bộ dữ liệu từ Health Connect (số bước chân, cân nặng) – chỉ dữ liệu người dùng đã cho phép đọc.
"""

from datetime import date

from fastapi import APIRouter, Depends
from sqlmodel import Session

from src.backend.core.config import settings
from src.backend.models.database import get_session
from src.backend.services.api_security import rate_limit_dependency
from src.backend.services.auth_guard import AuthenticatedUser, get_current_user, verify_csrf_protection
from src.backend.services.health_sync_service import (
    EnergyDay,
    HealthSummary,
    HealthSyncRequest,
    HealthSyncResult,
    energy_for_day,
    health_summary,
    sync_health,
)

router = APIRouter(prefix="/api/v1/health", tags=["Health Connect"])


@router.post("/sync", response_model=HealthSyncResult, summary="Nhận số bước chân và cân nặng từ Health Connect",
             dependencies=[Depends(verify_csrf_protection), Depends(rate_limit_dependency("health_sync", settings.DATA_MUTATION_RATE_LIMIT))])
def sync(req: HealthSyncRequest, user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    return sync_health(session, user.id, req)


@router.get("/summary", response_model=HealthSummary, summary="Số bước chân 7 ngày và cân nặng gần nhất")
def summary(user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    return health_summary(session, user.id)


@router.get("/energy", response_model=EnergyDay, summary="Tổng calo đã tiêu thụ trong ngày: BMR + calo vận động đo được")
def energy(target_date: date | None = None, user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    return energy_for_day(session, user.id, target_date)
