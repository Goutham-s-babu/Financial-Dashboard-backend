from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_role
from app.schemas.dashboard import SummaryOut, CategoryBreakdown, TrendPeriod
from app.services.dashboard_service import DashboardService
from app.models.user import User

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get(
    "/summary",
    response_model=SummaryOut,
    summary="Overall income/expense summary (viewer+)",
)
def get_summary(
    current_user: User = Depends(require_role("viewer", "analyst", "admin")),
    db: Session = Depends(get_db),
):
    service = DashboardService(db)
    return service.get_summary()


@router.get(
    "/by-category",
    response_model=list[CategoryBreakdown],
    summary="Breakdown by category (viewer+)",
)
def get_by_category(
    current_user: User = Depends(require_role("viewer", "analyst", "admin")),
    db: Session = Depends(get_db),
):
    service = DashboardService(db)
    return service.get_by_category()


@router.get(
    "/trends",
    response_model=list[TrendPeriod],
    summary="Income/expense trends over time (analyst+)",
)
def get_trends(
    period: Literal["monthly", "weekly"] = Query(default="monthly"),
    months: int = Query(default=12, ge=1, le=24),
    current_user: User = Depends(require_role("analyst", "admin")),
    db: Session = Depends(get_db),
):
    service = DashboardService(db)
    return service.get_trends(period=period, months=months)
