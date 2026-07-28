from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def now() -> datetime:
    return datetime.utcnow()


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now, nullable=False)


class Operator(TimestampMixin, Base):
    __tablename__ = "operators"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="ACTIVE", nullable=False)


class TikTokAccount(TimestampMixin, Base):
    __tablename__ = "tiktok_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    username: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    market: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="ACTIVE", nullable=False)
    source: Mapped[str] = mapped_column(String(40), default="MOCK_SEED", nullable=False)

    authorizations: Mapped[list["Authorization"]] = relationship(back_populates="account")


class TikTokShop(TimestampMixin, Base):
    __tablename__ = "tiktok_shops"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    market: Mapped[str] = mapped_column(String(20), nullable=False)
    platform_shop_id: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="ACTIVE", nullable=False)
    source: Mapped[str] = mapped_column(String(40), default="MOCK_SEED", nullable=False)


class Authorization(TimestampMixin, Base):
    __tablename__ = "authorizations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("tiktok_accounts.id"), nullable=False)
    shop_id: Mapped[int | None] = mapped_column(ForeignKey("tiktok_shops.id"), nullable=True)
    provider: Mapped[str] = mapped_column(String(60), default="MOCK_TIKTOK", nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="PENDING", nullable=False)
    scopes_json: Mapped[str] = mapped_column(Text, nullable=False)
    access_token_mock: Mapped[str] = mapped_column(String(255), nullable=False)
    refresh_token_mock: Mapped[str] = mapped_column(String(255), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    account: Mapped[TikTokAccount] = relationship(back_populates="authorizations")
    shop: Mapped[TikTokShop | None] = relationship()


class Product(TimestampMixin, Base):
    __tablename__ = "products"
    __table_args__ = (UniqueConstraint("shop_id", "sku", name="uq_products_shop_sku"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    shop_id: Mapped[int] = mapped_column(ForeignKey("tiktok_shops.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    sku: Mapped[str] = mapped_column(String(120), nullable=False)
    platform_product_id: Mapped[str] = mapped_column(String(120), nullable=False)
    market: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="ACTIVE", nullable=False)
    allow_attachment: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    source: Mapped[str] = mapped_column(String(40), default="MOCK_SEED", nullable=False)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    shop: Mapped[TikTokShop] = relationship()


class GenerationTask(TimestampMixin, Base):
    __tablename__ = "generation_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    task_type: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="COMPLETED", nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    output_asset_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ContentAsset(TimestampMixin, Base):
    __tablename__ = "content_assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asset_type: Mapped[str] = mapped_column(String(20), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source: Mapped[str] = mapped_column(String(40), nullable=False)
    generation_task_id: Mapped[int | None] = mapped_column(ForeignKey("generation_tasks.id"), nullable=True)
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"), nullable=True)
    review_status: Mapped[str] = mapped_column(String(40), default="DRAFT", nullable=False)

    generation_task: Mapped[GenerationTask | None] = relationship()
    product: Mapped[Product | None] = relationship()


class ReviewRecord(Base):
    __tablename__ = "review_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    content_asset_id: Mapped[int] = mapped_column(ForeignKey("content_assets.id"), nullable=False)
    reviewer_id: Mapped[int] = mapped_column(ForeignKey("operators.id"), nullable=False)
    decision: Mapped[str] = mapped_column(String(20), nullable=False)
    checklist_json: Mapped[str] = mapped_column(Text, nullable=False)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, nullable=False)

    content_asset: Mapped[ContentAsset] = relationship()
    reviewer: Mapped[Operator] = relationship()


class PublishTask(TimestampMixin, Base):
    __tablename__ = "publish_tasks"
    __table_args__ = (UniqueConstraint("idempotency_key", name="uq_publish_tasks_idempotency_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    idempotency_key: Mapped[str] = mapped_column(String(160), nullable=False)
    content_asset_id: Mapped[int] = mapped_column(ForeignKey("content_assets.id"), nullable=False)
    account_id: Mapped[int] = mapped_column(ForeignKey("tiktok_accounts.id"), nullable=False)
    shop_id: Mapped[int] = mapped_column(ForeignKey("tiktok_shops.id"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    authorization_id: Mapped[int] = mapped_column(ForeignKey("authorizations.id"), nullable=False)
    caption: Mapped[str] = mapped_column(String(2200), nullable=False)
    hashtags_json: Mapped[str] = mapped_column(Text, nullable=False)
    visibility: Mapped[str] = mapped_column(String(40), nullable=False)
    allow_comments: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    commercial_content_declared: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ai_content_declared: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="QUEUED", nullable=False)
    platform_publish_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    platform_video_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    submitted_by: Mapped[int] = mapped_column(ForeignKey("operators.id"), nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(DateTime, default=now, nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    content_asset: Mapped[ContentAsset] = relationship()
    account: Mapped[TikTokAccount] = relationship()
    shop: Mapped[TikTokShop] = relationship()
    product: Mapped[Product] = relationship()
    authorization: Mapped[Authorization] = relationship()


class PublishStatusEvent(Base):
    __tablename__ = "publish_status_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    publish_task_id: Mapped[int] = mapped_column(ForeignKey("publish_tasks.id"), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    to_status: Mapped[str] = mapped_column(String(40), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(40), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, nullable=False)

    publish_task: Mapped[PublishTask] = relationship()


class PlatformVideo(Base):
    __tablename__ = "platform_videos"
    __table_args__ = (UniqueConstraint("platform_video_id", name="uq_platform_video_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    publish_task_id: Mapped[int] = mapped_column(ForeignKey("publish_tasks.id"), nullable=False)
    account_id: Mapped[int] = mapped_column(ForeignKey("tiktok_accounts.id"), nullable=False)
    platform_video_id: Mapped[str] = mapped_column(String(160), nullable=False)
    published_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    source: Mapped[str] = mapped_column(String(40), default="MOCK_TIKTOK_API", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, nullable=False)

    publish_task: Mapped[PublishTask] = relationship()
    account: Mapped[TikTokAccount] = relationship()


class PerformanceSnapshot(Base):
    __tablename__ = "performance_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    platform_video_id: Mapped[int] = mapped_column(ForeignKey("platform_videos.id"), nullable=False)
    views: Mapped[int] = mapped_column(Integer, nullable=False)
    likes: Mapped[int] = mapped_column(Integer, nullable=False)
    comments: Mapped[int] = mapped_column(Integer, nullable=False)
    shares: Mapped[int] = mapped_column(Integer, nullable=False)
    engagement_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    captured_at: Mapped[datetime] = mapped_column(DateTime, default=now, nullable=False)
    source: Mapped[str] = mapped_column(String(40), default="MOCK_TIKTOK_API", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, nullable=False)

    platform_video: Mapped[PlatformVideo] = relationship()


class SyncRun(Base):
    __tablename__ = "sync_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sync_type: Mapped[str] = mapped_column(String(60), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(60), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    processed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    success_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failure_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=now, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    source: Mapped[str] = mapped_column(String(40), default="MOCK_TIKTOK_API", nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("operators.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(80), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(80), nullable=False)
    result: Mapped[str] = mapped_column(String(40), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    request_id: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, nullable=False)

    actor: Mapped[Operator | None] = relationship()
