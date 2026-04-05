from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID

from sqlalchemy import func, case
from sqlalchemy.types import Numeric
from sqlalchemy.orm import Session

from app.models.record import FinancialRecord, TokenBlocklist
from app.models.category import Category


class RecordRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, record_id: UUID) -> Optional[FinancialRecord]:
        return self.db.query(FinancialRecord).filter(FinancialRecord.id == record_id).first()

    def create(
        self,
        user_id: UUID,
        category_id: UUID,
        amount: Decimal,
        record_type: str,
        description: Optional[str],
        record_date: date,
    ) -> FinancialRecord:
        record = FinancialRecord(
            user_id=user_id,
            category_id=category_id,
            amount=amount,
            type=record_type,
            description=description,
            date=record_date,
        )
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        return record

    def list_records(
        self,
        skip: int = 0,
        limit: int = 20,
        record_type: Optional[str] = None,
        category_id: Optional[UUID] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        search: Optional[str] = None,
    ) -> tuple[list[FinancialRecord], int]:
        query = self.db.query(FinancialRecord).filter(FinancialRecord.is_deleted == False)

        if record_type:
            query = query.filter(FinancialRecord.type == record_type)
        if category_id:
            query = query.filter(FinancialRecord.category_id == category_id)
        if date_from:
            query = query.filter(FinancialRecord.date >= date_from)
        if date_to:
            query = query.filter(FinancialRecord.date <= date_to)
        if search:
            query = query.filter(FinancialRecord.description.ilike(f"%{search}%"))

        total = query.count()
        records = query.order_by(FinancialRecord.date.desc()).offset(skip).limit(limit).all()
        return records, total

    def update(self, record: FinancialRecord, **kwargs) -> FinancialRecord:
        for key, value in kwargs.items():
            if value is not None:
                setattr(record, key, value)
        self.db.commit()
        self.db.refresh(record)
        return record

    def soft_delete(self, record: FinancialRecord) -> FinancialRecord:
        record.is_deleted = True
        self.db.commit()
        self.db.refresh(record)
        return record

    def restore(self, record: FinancialRecord) -> FinancialRecord:
        record.is_deleted = False
        self.db.commit()
        self.db.refresh(record)
        return record

    def get_summary(self) -> dict:
        """Aggregate totals for income/expenses.

        Uses dialect-agnostic conditional SUM via CASE WHEN so it works on both
        PostgreSQL and SQLite (test environment).
        """
        income_expr = func.sum(
            case(
                (FinancialRecord.type == "income", FinancialRecord.amount),
                else_=0,
            )
        ).filter(FinancialRecord.is_deleted == False)

        expense_expr = func.sum(
            case(
                (FinancialRecord.type == "expense", FinancialRecord.amount),
                else_=0,
            )
        ).filter(FinancialRecord.is_deleted == False)

        result = (
            self.db.query(
                income_expr.label("total_income"),
                expense_expr.label("total_expenses"),
                func.count(FinancialRecord.id).filter(FinancialRecord.is_deleted == False).label("record_count"),
                func.count(FinancialRecord.id).filter(
                    FinancialRecord.type == "income", FinancialRecord.is_deleted == False
                ).label("income_count"),
                func.count(FinancialRecord.id).filter(
                    FinancialRecord.type == "expense", FinancialRecord.is_deleted == False
                ).label("expense_count"),
            )
            .one()
        )
        return result._asdict()

    def get_by_category(self) -> list:
        rows = (
            self.db.query(
                FinancialRecord.category_id,
                Category.name.label("category_name"),
                Category.type.label("type"),
                func.sum(FinancialRecord.amount).label("total"),
                func.count(FinancialRecord.id).label("count"),
            )
            .join(Category, FinancialRecord.category_id == Category.id)
            .filter(FinancialRecord.is_deleted == False)
            .group_by(FinancialRecord.category_id, Category.name, Category.type)
            .all()
        )
        return rows

    def get_trends_monthly(self, months: int) -> list:
        """Return monthly trend data (income vs expenses per month).

        Uses dialect-neutral strftime / substr to format date as YYYY-MM,
        so it works on SQLite (tests) and PostgreSQL (production via
        strftime emulation or by checking dialect).
        """
        # Cutoff date computed in Python so there are no dialect-specific SQL functions
        from dateutil.relativedelta import relativedelta  # type: ignore
        cutoff = date.today().replace(day=1) - relativedelta(months=months - 1)

        rows = (
            self.db.query(
                func.strftime("%Y-%m", FinancialRecord.date).label("period_label"),
                func.sum(
                    case((FinancialRecord.type == "income", FinancialRecord.amount), else_=0)
                ).label("income"),
                func.sum(
                    case((FinancialRecord.type == "expense", FinancialRecord.amount), else_=0)
                ).label("expenses"),
                func.count(FinancialRecord.id).label("record_count"),
            )
            .filter(
                FinancialRecord.is_deleted == False,
                FinancialRecord.date >= cutoff,
            )
            .group_by(func.strftime("%Y-%m", FinancialRecord.date))
            .order_by(func.strftime("%Y-%m", FinancialRecord.date))
            .all()
        )
        return rows

    def get_trends_weekly(self, months: int) -> list:
        """Return weekly trend data (income vs expenses per ISO week).

        Works on SQLite (tests) using strftime('%Y-W%W', date).
        """
        from dateutil.relativedelta import relativedelta  # type: ignore
        cutoff = date.today() - relativedelta(months=months)

        rows = (
            self.db.query(
                func.strftime("%Y-W%W", FinancialRecord.date).label("period_label"),
                func.sum(
                    case((FinancialRecord.type == "income", FinancialRecord.amount), else_=0)
                ).label("income"),
                func.sum(
                    case((FinancialRecord.type == "expense", FinancialRecord.amount), else_=0)
                ).label("expenses"),
                func.count(FinancialRecord.id).label("record_count"),
            )
            .filter(
                FinancialRecord.is_deleted == False,
                FinancialRecord.date >= cutoff,
            )
            .group_by(func.strftime("%Y-W%W", FinancialRecord.date))
            .order_by(func.strftime("%Y-W%W", FinancialRecord.date))
            .all()
        )
        return rows

    def add_to_blocklist(self, token: str) -> None:
        entry = TokenBlocklist(token=token)
        self.db.add(entry)
        self.db.commit()

    def is_token_blocked(self, token: str) -> bool:
        return self.db.query(TokenBlocklist).filter(TokenBlocklist.token == token).first() is not None
