from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select

from app.db import init_db, session_scope
from app.models import (
    AuditLog,
    Authorization,
    ContentAsset,
    GenerationTask,
    Operator,
    PerformanceSnapshot,
    PlatformVideo,
    Product,
    PublishStatusEvent,
    PublishTask,
    SyncRun,
    TikTokAccount,
    TikTokShop,
)
from app.services.core import PerformanceService, to_json


def get_or_create(db, model, defaults: dict | None = None, **where):
    obj = db.scalar(select(model).filter_by(**where))
    if obj:
        return obj
    obj = model(**where, **(defaults or {}))
    db.add(obj)
    db.flush()
    return obj


def seed() -> None:
    init_db()
    with session_scope() as db:
        operator = get_or_create(db, Operator, display_name="Andy", email="andy@example.local", defaults={"status": "ACTIVE"})

        account_active = get_or_create(db, TikTokAccount, username="mock_active_creator", defaults={"display_name": "Mock Active Creator", "market": "US", "status": "ACTIVE", "source": "MOCK_SEED"})
        account_expired = get_or_create(db, TikTokAccount, username="mock_expired_creator", defaults={"display_name": "Mock Expired Creator", "market": "US", "status": "ACTIVE", "source": "MOCK_SEED"})

        shop_us = get_or_create(db, TikTokShop, platform_shop_id="mock_shop_us_001", defaults={"name": "Mock US Shop", "market": "US", "status": "ACTIVE", "source": "MOCK_SEED"})
        shop_uk = get_or_create(db, TikTokShop, platform_shop_id="mock_shop_uk_001", defaults={"name": "Mock UK Shop", "market": "UK", "status": "ACTIVE", "source": "MOCK_SEED"})

        product_active = get_or_create(db, Product, shop_id=shop_us.id, sku="SKU-ACTIVE", defaults={"name": "Active Mock Product", "platform_product_id": "mock_product_active", "market": "US", "status": "ACTIVE", "allow_attachment": True, "source": "MOCK_SEED", "last_synced_at": datetime.utcnow()})
        get_or_create(db, Product, shop_id=shop_us.id, sku="SKU-INACTIVE", defaults={"name": "Inactive Mock Product", "platform_product_id": "mock_product_inactive", "market": "US", "status": "INACTIVE", "allow_attachment": True, "source": "MOCK_SEED", "last_synced_at": datetime.utcnow()})
        get_or_create(db, Product, shop_id=shop_us.id, sku="SKU-NOATTACH", defaults={"name": "No Attachment Mock Product", "platform_product_id": "mock_product_noattach", "market": "US", "status": "ACTIVE", "allow_attachment": False, "source": "MOCK_SEED", "last_synced_at": datetime.utcnow()})
        get_or_create(db, Product, shop_id=shop_uk.id, sku="SKU-OTHER-SHOP", defaults={"name": "Other Shop Product", "platform_product_id": "mock_product_other_shop", "market": "UK", "status": "ACTIVE", "allow_attachment": True, "source": "MOCK_SEED", "last_synced_at": datetime.utcnow()})

        auth_active = get_or_create(
            db,
            Authorization,
            account_id=account_active.id,
            shop_id=shop_us.id,
            provider="MOCK_TIKTOK",
            access_token_mock="mock_access_seed_active_1234",
            refresh_token_mock="mock_refresh_seed_active_9876",
            defaults={"status": "ACTIVE", "scopes_json": to_json(["profile.read", "video.publish", "video.status.read", "shop.product.read", "performance.read"]), "expires_at": datetime.utcnow() + timedelta(days=30), "last_verified_at": datetime.utcnow()},
        )
        auth_expired = get_or_create(
            db,
            Authorization,
            account_id=account_expired.id,
            shop_id=shop_us.id,
            provider="MOCK_TIKTOK",
            access_token_mock="mock_access_seed_expired_1234",
            refresh_token_mock="mock_refresh_seed_expired_9876",
            defaults={"status": "ACTIVE", "scopes_json": to_json(["profile.read", "video.publish"]), "expires_at": datetime.utcnow() - timedelta(days=1), "last_verified_at": datetime.utcnow() - timedelta(days=2)},
        )
        get_or_create(
            db,
            Authorization,
            account_id=account_active.id,
            shop_id=shop_us.id,
            provider="MOCK_TIKTOK",
            access_token_mock="mock_access_seed_readonly_1234",
            refresh_token_mock="mock_refresh_seed_readonly_9876",
            defaults={"status": "ACTIVE", "scopes_json": to_json(["profile.read"]), "expires_at": datetime.utcnow() + timedelta(days=30), "last_verified_at": datetime.utcnow()},
        )

        def asset(filename: str, asset_type: str, review_status: str, prompt: str):
            existing = db.scalar(select(ContentAsset).where(ContentAsset.filename == filename))
            if existing:
                return existing
            task = GenerationTask(task_type=asset_type, status="COMPLETED", prompt=prompt, model="mock-generator", completed_at=datetime.utcnow())
            db.add(task)
            db.flush()
            obj = ContentAsset(asset_type=asset_type, filename=filename, file_path=None, mime_type="video/mp4" if asset_type == "VIDEO" else "image/png", source="MOCK_SEED", generation_task_id=task.id, product_id=product_active.id, review_status=review_status, duration_seconds=10 if asset_type == "VIDEO" else None, width=1080, height=1920)
            db.add(obj)
            db.flush()
            task.output_asset_id = obj.id
            return obj

        pending_video = asset("mock_pending_review_video.mp4", "VIDEO", "PENDING_REVIEW", "待审核视频")
        approved_video = asset("mock_approved_video.mp4", "VIDEO", "APPROVED", "已通过视频")
        rejected_video = asset("mock_rejected_video.mp4", "VIDEO", "REJECTED", "被驳回视频")
        image_asset = asset("mock_approved_image.png", "IMAGE", "APPROVED", "已通过图片")

        def publish_task(key: str, status: str, asset_obj: ContentAsset):
            existing = db.scalar(select(PublishTask).where(PublishTask.idempotency_key == key))
            if existing:
                return existing
            task = PublishTask(
                idempotency_key=key,
                content_asset_id=asset_obj.id,
                account_id=account_active.id,
                shop_id=shop_us.id,
                product_id=product_active.id,
                authorization_id=auth_active.id,
                caption=f"Seed {status} caption",
                hashtags_json=to_json(["#mock", "#seed"]),
                visibility="PUBLIC",
                allow_comments=True,
                commercial_content_declared=False,
                ai_content_declared=True,
                status=status,
                submitted_by=operator.id,
                submitted_at=datetime.utcnow(),
                platform_publish_id=f"mock_publish_seed_{status.lower()}" if status in {"UPLOADING", "PROCESSING", "PUBLISHED", "FAILED"} else None,
                platform_video_id=f"mock_video_seed_{status.lower()}" if status == "PUBLISHED" else None,
                error_code="MOCK_PLATFORM_ERROR" if status == "FAILED" else None,
                error_message="Seed failure" if status == "FAILED" else None,
                published_at=datetime.utcnow() if status == "PUBLISHED" else None,
            )
            db.add(task)
            db.flush()
            db.add(PublishStatusEvent(publish_task_id=task.id, from_status="DRAFT", to_status="QUEUED", reason="Seed task", source="MOCK_SEED"))
            if status != "QUEUED":
                db.add(PublishStatusEvent(publish_task_id=task.id, from_status="QUEUED", to_status=status, reason="Seed state", source="MOCK_SEED"))
            return task

        publish_task("seed-queued", "QUEUED", approved_video)
        publish_task("seed-processing", "PROCESSING", approved_video)
        published = publish_task("seed-published", "PUBLISHED", approved_video)
        publish_task("seed-failed", "FAILED", approved_video)

        platform_video = db.scalar(select(PlatformVideo).where(PlatformVideo.publish_task_id == published.id))
        if not platform_video:
            platform_video = PlatformVideo(publish_task_id=published.id, account_id=account_active.id, platform_video_id=published.platform_video_id or "mock_video_seed_published", published_at=published.published_at or datetime.utcnow(), source="MOCK_TIKTOK_API")
            db.add(platform_video)
            db.flush()
        existing_snapshots = db.scalars(select(PerformanceSnapshot).where(PerformanceSnapshot.platform_video_id == platform_video.id)).all()
        if len(existing_snapshots) < 2:
            for views, likes, comments, shares in [(1000, 90, 10, 8), (1250, 120, 14, 11)][len(existing_snapshots):]:
                db.add(PerformanceSnapshot(platform_video_id=platform_video.id, views=views, likes=likes, comments=comments, shares=shares, engagement_rate=PerformanceService.engagement_rate(views, likes, comments, shares), captured_at=datetime.utcnow(), source="MOCK_TIKTOK_API"))

        if not db.scalar(select(SyncRun).where(SyncRun.sync_type == "ACCOUNT_VALIDATE")):
            db.add(SyncRun(sync_type="ACCOUNT_VALIDATE", resource_type="Authorization", resource_id=str(auth_active.id), status="SUCCESS", processed_count=1, success_count=1, finished_at=datetime.utcnow(), source="MOCK_TIKTOK_API"))
            db.add(SyncRun(sync_type="PRODUCTS", resource_type="TikTokShop", resource_id=str(shop_us.id), status="SUCCESS", processed_count=3, success_count=3, finished_at=datetime.utcnow(), source="MOCK_TIKTOK_API"))
            db.add(SyncRun(sync_type="PUBLISH_STATUS", resource_type="PublishTask", resource_id=str(published.id), status="SUCCESS", processed_count=1, success_count=1, finished_at=datetime.utcnow(), source="MOCK_TIKTOK_API"))
            db.add(SyncRun(sync_type="PERFORMANCE", resource_type="PlatformVideo", resource_id=str(platform_video.id), status="SUCCESS", processed_count=2, success_count=2, finished_at=datetime.utcnow(), source="MOCK_TIKTOK_API"))

        if not db.scalar(select(AuditLog).where(AuditLog.action == "SEED_DEMO_DATA")):
            db.add(AuditLog(actor_id=operator.id, action="SEED_DEMO_DATA", resource_type="Database", resource_id="demo", result="SUCCESS", summary="Seeded Mock TikTok reference data without real credentials", request_id="seed-demo"))

        # Keep variables referenced for tests and linters.
        _ = (auth_expired, pending_video, rejected_video, image_asset)


if __name__ == "__main__":
    seed()
    print("Seed data ready.")
