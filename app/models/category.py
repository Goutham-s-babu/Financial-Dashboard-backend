import uuid
from sqlalchemy import Column, String, Boolean, DateTime, ForeignKey, Numeric, Date, Enum as SAEnum, func
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base


class Category(Base):
    __tablename__ = "categories"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, unique=True, nullable=False, index=True)
    type = Column(SAEnum("income", "expense", name="category_type_enum"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    records = relationship("FinancialRecord", back_populates="category")
