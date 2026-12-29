from datetime import datetime
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, LargeBinary, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base

class Tenant(Base):
    __tablename__ = "tenants"
    id: Mapped[int] = mapped_column(primary_key=True)
    store_name: Mapped[str] = mapped_column(String(120))
    domain: Mapped[str] = mapped_column(String(255), unique=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="merchant")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    store_key: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    api_key_hash: Mapped[str] = mapped_column(String(255))
    allowed_origins: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    products = relationship("Product", back_populates="tenant", cascade="all, delete-orphan")
    config = relationship("WidgetConfig", back_populates="tenant", uselist=False, cascade="all, delete-orphan")

class Product(Base):
    __tablename__ = "products"
    __table_args__ = (UniqueConstraint("tenant_id", "sku", name="uq_tenant_sku"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    sku: Mapped[str] = mapped_column(String(80), index=True)
    category: Mapped[str] = mapped_column(String(80), default="Apparel")
    description: Mapped[str] = mapped_column(Text, default="")
    cut: Mapped[str] = mapped_column(String(20), default="Regular")
    stretch: Mapped[bool] = mapped_column(Boolean, default=False)
    size_unit: Mapped[str] = mapped_column(String(2), default="cm")
    custom_measurements: Mapped[list] = mapped_column(JSON, default=list)
    tenant = relationship("Tenant", back_populates="products")
    size_rows = relationship("SizeRow", back_populates="product", cascade="all, delete-orphan")

class SizeRow(Base):
    __tablename__ = "size_rows"
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    label: Mapped[str] = mapped_column(String(20))
    chest: Mapped[float | None] = mapped_column(Float, nullable=True)
    waist: Mapped[float | None] = mapped_column(Float, nullable=True)
    hip: Mapped[float | None] = mapped_column(Float, nullable=True)
    length: Mapped[float | None] = mapped_column(Float, nullable=True)
    inseam: Mapped[float | None] = mapped_column(Float, nullable=True)
    shoulder: Mapped[float | None] = mapped_column(Float, nullable=True)
    measurements: Mapped[dict] = mapped_column(JSON, default=dict)
    product = relationship("Product", back_populates="size_rows")

class WidgetConfig(Base):
    __tablename__ = "widget_configs"
    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), unique=True)
    primary_color: Mapped[str] = mapped_column(String(16), default="#FF5A36")
    background_color: Mapped[str] = mapped_column(String(16), default="#FFF6EC")
    font: Mapped[str] = mapped_column(String(60), default="Inter")
    radius: Mapped[int] = mapped_column(Integer, default=14)
    language: Mapped[str] = mapped_column(String(10), default="en")
    units: Mapped[str] = mapped_column(String(10), default="cm")
    confidence_threshold: Mapped[int] = mapped_column(Integer, default=70)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    categories: Mapped[str] = mapped_column(Text, default="")
    ab_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    traffic_percentage: Mapped[int] = mapped_column(Integer, default=50)
    tenant = relationship("Tenant", back_populates="config")

class OrderLine(Base):
    __tablename__ = "order_lines"
    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    order_id: Mapped[str] = mapped_column(String(80), index=True)
    sku: Mapped[str] = mapped_column(String(80), index=True)
    size: Mapped[str] = mapped_column(String(20))
    recommendation_event_id: Mapped[int | None] = mapped_column(ForeignKey("recommendation_events.id"), nullable=True, index=True)
    returned: Mapped[bool] = mapped_column(Boolean, default=False)
    return_reason: Mapped[str | None] = mapped_column(String(120), nullable=True)
    ordered_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class RecommendationEvent(Base):
    __tablename__ = "recommendation_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    session_id: Mapped[str] = mapped_column(String(80))
    height_cm: Mapped[float] = mapped_column(Float)
    fit_preference: Mapped[str] = mapped_column(String(20))
    reference_brand: Mapped[str] = mapped_column(String(80))
    reference_size: Mapped[str] = mapped_column(String(20))
    reference_gender: Mapped[str] = mapped_column(String(20), default="Unisex")
    reference_region: Mapped[str] = mapped_column(String(24), default="US")
    brand_mapping_id: Mapped[int | None] = mapped_column(ForeignKey("brand_size_mappings.id"), nullable=True)
    body_ranges: Mapped[dict] = mapped_column(JSON, default=dict)
    candidate_features: Mapped[list] = mapped_column(JSON, default=list)
    recommended_size: Mapped[str] = mapped_column(String(20))
    confidence: Mapped[float] = mapped_column(Float)
    engine_version: Mapped[str] = mapped_column(String(80), default="rule-based-v2")
    accepted: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    ab_group: Mapped[str] = mapped_column(String(20), default="widget")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class BrandSizeMapping(Base):
    __tablename__ = "brand_size_mappings"
    __table_args__ = (UniqueConstraint("brand", "gender", "category", "region", "size_label", name="uq_brand_size_mapping"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    brand: Mapped[str] = mapped_column(String(120), index=True)
    gender: Mapped[str] = mapped_column(String(20), index=True)
    category: Mapped[str] = mapped_column(String(80), index=True)
    region: Mapped[str] = mapped_column(String(24), index=True)
    size_label: Mapped[str] = mapped_column(String(20))
    chest_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    chest_max: Mapped[float | None] = mapped_column(Float, nullable=True)
    waist_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    waist_max: Mapped[float | None] = mapped_column(Float, nullable=True)
    hip_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    hip_max: Mapped[float | None] = mapped_column(Float, nullable=True)
    measurement_unit: Mapped[str] = mapped_column(String(2), default="cm")
    source: Mapped[str] = mapped_column(String(255))
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    verified: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class RecommendationFeedback(Base):
    __tablename__ = "recommendation_feedback"
    __table_args__ = (UniqueConstraint("recommendation_event_id", "source", name="uq_event_feedback_source"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    recommendation_event_id: Mapped[int] = mapped_column(ForeignKey("recommendation_events.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    recommended_size: Mapped[str] = mapped_column(String(20))
    fit_preference: Mapped[str] = mapped_column(String(20))
    reference_brand: Mapped[str] = mapped_column(String(80))
    reference_size: Mapped[str] = mapped_column(String(20))
    result: Mapped[str] = mapped_column(String(20))
    source: Mapped[str] = mapped_column(String(24))
    verified: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    order_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class RecommendationModel(Base):
    __tablename__ = "recommendation_models"
    id: Mapped[int] = mapped_column(primary_key=True)
    version: Mapped[str] = mapped_column(String(80), unique=True)
    algorithm: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(24), index=True)
    accuracy: Mapped[float | None] = mapped_column(Float, nullable=True)
    sample_count: Mapped[int] = mapped_column(Integer, default=0)
    artifact_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    artifact_data: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    activated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int | None] = mapped_column(ForeignKey("tenants.id"), nullable=True, index=True)
    actor: Mapped[str] = mapped_column(String(255))
    action: Mapped[str] = mapped_column(String(120))
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class RateLimitCounter(Base):
    __tablename__ = "rate_limit_counters"
    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    window: Mapped[int] = mapped_column(Integer)
    count: Mapped[int] = mapped_column(Integer, default=0)

class CheckoutRecord(Base):
    __tablename__ = "checkout_records"
    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    session_id: Mapped[str] = mapped_column(String(255), unique=True)
    status: Mapped[str] = mapped_column(String(24), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
