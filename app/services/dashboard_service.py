from decimal import Decimal
from typing import Literal

from sqlalchemy.orm import Session

from app.repositories.record_repo import RecordRepository
from app.schemas.dashboard import SummaryOut, CategoryBreakdown, TrendPeriod


class DashboardService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.record_repo = RecordRepository(db)

    def get_summary(self) -> SummaryOut:
        data = self.record_repo.get_summary()
        total_income = Decimal(str(data["total_income"] or 0))
        total_expenses = Decimal(str(data["total_expenses"] or 0))
        return SummaryOut(
            total_income=total_income,
            total_expenses=total_expenses,
            net_balance=total_income - total_expenses,
            record_count=data["record_count"] or 0,
            income_count=data["income_count"] or 0,
            expense_count=data["expense_count"] or 0,
        )

    def get_by_category(self) -> list[CategoryBreakdown]:
        rows = self.record_repo.get_by_category()

        # Compute totals per type for percentage calculation
        income_total = Decimal("0")
        expense_total = Decimal("0")
        for row in rows:
            if row.type == "income":
                income_total += Decimal(str(row.total or 0))
            else:
                expense_total += Decimal(str(row.total or 0))

        result = []
        for row in rows:
            row_total = Decimal(str(row.total or 0))
            if row.type == "income":
                base = income_total
            else:
                base = expense_total

            percentage = float(row_total / base * 100) if base > 0 else 0.0

            result.append(
                CategoryBreakdown(
                    category_id=row.category_id,
                    category_name=row.category_name,
                    type=row.type,
                    total=row_total,
                    count=row.count,
                    percentage=round(percentage, 2),
                )
            )
        return result

    def get_trends(
        self,
        period: Literal["monthly", "weekly"] = "monthly",
        months: int = 12,
    ) -> list[TrendPeriod]:
        if period == "monthly":
            rows = self.record_repo.get_trends_monthly(months)
        else:
            rows = self.record_repo.get_trends_weekly(months)

        result = []
        for row in rows:
            income = Decimal(str(row.income or 0))
            expenses = Decimal(str(row.expenses or 0))
            result.append(
                TrendPeriod(
                    period_label=row.period_label,
                    income=income,
                    expenses=expenses,
                    net=income - expenses,
                    record_count=row.record_count or 0,
                )
            )
        return result
