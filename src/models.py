from datetime import datetime, timezone
from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String, Text, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.database import Base


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(60), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="CONTRIBUTOR")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    price_records: Mapped[list["PriceRecord"]] = relationship(back_populates="contributor")
    __table_args__ = (CheckConstraint("role IN (\'CONTRIBUTOR\', \'ADMIN\')", name="ck_users_role"),)


class Category(Base):
    __tablename__ = "categories"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    products: Mapped[list["Product"]] = relationship(back_populates="category")


class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160), index=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="RESTRICT"), index=True)
    unit: Mapped[str] = mapped_column(String(50))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    category: Mapped[Category] = relationship(back_populates="products")
    price_records: Mapped[list["PriceRecord"]] = relationship(back_populates="product")


class Market(Base):
    __tablename__ = "markets"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160), index=True)
    area: Mapped[str] = mapped_column(String(160), default="")
    zone: Mapped[str] = mapped_column(String(100), default="")
    latitude: Mapped[float | None] = mapped_column(nullable=True)
    longitude: Mapped[float | None] = mapped_column(nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    price_records: Mapped[list["PriceRecord"]] = relationship(back_populates="market")
    __table_args__ = (CheckConstraint("latitude IS NULL OR latitude BETWEEN -90 AND 90", name="ck_market_latitude"), CheckConstraint("longitude IS NULL OR longitude BETWEEN -180 AND 180", name="ck_market_longitude"))


class PriceRecord(Base):
    __tablename__ = "price_records"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), index=True)
    market_id: Mapped[int] = mapped_column(ForeignKey("markets.id", ondelete="RESTRICT"), index=True)
    contributor_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    price: Mapped[float] = mapped_column(Numeric(12, 2))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    source_note: Mapped[str] = mapped_column(Text, default="")
    photo_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="PENDING", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    product: Mapped[Product] = relationship(back_populates="price_records")
    market: Mapped[Market] = relationship(back_populates="price_records")
    contributor: Mapped[User] = relationship(back_populates="price_records")
    reviews: Mapped[list["PriceReview"]] = relationship(back_populates="price_record", cascade="all, delete-orphan")
    __table_args__ = (CheckConstraint("price > 0", name="ck_price_positive"), CheckConstraint("status IN (\'PENDING\', \'APPROVED\', \'REJECTED\')", name="ck_price_record_status"), Index("ix_price_records_product_market_observed_status", "product_id", "market_id", "observed_at", "status"))


class PriceReview(Base):
    __tablename__ = "price_reviews"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    price_record_id: Mapped[int] = mapped_column(ForeignKey("price_records.id", ondelete="CASCADE"), index=True)
    admin_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    decision: Mapped[str] = mapped_column(String(20))
    reason: Mapped[str] = mapped_column(Text, default="")
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    price_record: Mapped[PriceRecord] = relationship(back_populates="reviews")
    __table_args__ = (CheckConstraint("decision IN (\'APPROVED\', \'REJECTED\')", name="ck_price_review_decision"),)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action: Mapped[str] = mapped_column(String(100))
    entity: Mapped[str] = mapped_column(String(100))
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")
