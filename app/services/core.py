from __future__ import annotations

import json
import os
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.tiktok import MockTikTokAdapter
from app.errors import AppError, ConflictError
from app.models import (
    Authorization,
    ContentAsset,
    Operator,
    PerformanceSnapshot,
    PlatformVideo,
    Product,
    PublishStatusEvent,
    PublishTask,
    ReviewRecord,
    SyncRun,
    TikTokAccount,
    TikTokShop,
    now,
)
from app.services.audit import AuditService

INTERNAL_SCOPES = ["profile.read", "video.publish", "video.status.read", "shop.product.read", "performance.read"]
REVIEW_CHECKS = [
    "visual_quality_checked",
    "brand_text_checked",
    "product_match_checked",
    "copyright_checked",
    "account_fit_checked",
    "no_auto_publish_checked",
]


def to_json(values) -> str:
    return json.dumps(values, ensure_ascii=False, sort_keys=True)


def from_json(raw: str):
    return json.loads(raw or "[]")


def mask_token(token: str | None) -> str | None:
    if not token:
        return None
    if len(token) <= 4:
        return "****"
    if len(token) <= 8:
        return f"{token[0]}****{token[-1]}"
    if token.startswith("mock_access_"):
        return f"mock_access_****{token[-4:]}"
    return f"{token[:4]}****{token[-4:]}"


def normalize_hashtags(raw: str | list[str]) -> list[str]:
    if isinstance(raw, str):
        candidates = raw.replace(",", " ").split()
    else:
        candidates = raw
    result: list[str] = []
    for item in candidates:
        tag = item.strip()
        if not tag:
            continue
        tag = tag[1:] if tag.startswith("#") else tag
        normalized = "#" + "".join(ch for ch in tag if ch.isalnum() or ch in {"_", "-"})
        if len(normalized) > 1 and normalized not in result:
            result.append(normalized)
    return result


class OperatorService:
    def __init__(self, db: Session):
        self.db = db

    def current(self, name: str = "Andy", email: str = "andy@example.local") -> Operator:
        operator = self.db.scalar(select(Operator).where(Operator.email == email))
        if operator:
            return operator
        operator = Operator(display_name=name, email=email, status="ACTIVE")
        self.db.add(operator)
        self.db.flush()
        return operator


class AuthorizationService:
    def __init__(self, db: Session, adapter: MockTikTokAdapter | None = None):
        self.db = db
        self.adapter = adapter or MockTikTokAdapter()
        self.audit = AuditService(db)

    def create_mock_authorization(self, account_id: int, shop_id: int | None, scopes: list[str], actor_id: int) -> Authorization:
        account = self.db.get(TikTokAccount, account_id)
        if not account:
            raise AppError("ACCOUNT_NOT_FOUND", "TikTok account not found.", 404)
        if shop_id and not self.db.get(TikTokShop, shop_id):
            raise AppError("SHOP_NOT_FOUND", "TikTok shop not found.", 404)
        clean_scopes = [scope for scope in scopes if scope in INTERNAL_SCOPES]
        payload = self.adapter.complete_authorization(account_id, clean_scopes)
        auth = Authorization(
            account_id=account_id,
            shop_id=shop_id,
            provider="MOCK_TIKTOK",
            status="ACTIVE",
            scopes_json=to_json(clean_scopes),
            access_token_mock=payload["access_token_mock"],
            refresh_token_mock=payload["refresh_token_mock"],
            expires_at=payload["expires_at"],
            last_verified_at=payload["last_verified_at"],
        )
        self.db.add(auth)
        self.db.flush()
        self.audit.log("AUTHORIZATION_CREATED", "Authorization", auth.id, summary=f"Mock authorization scopes={clean_scopes}", actor_id=actor_id)
        return auth

    def revoke(self, authorization_id: int, actor_id: int) -> Authorization:
        auth = self.db.get(Authorization, authorization_id)
        if not auth:
            raise AppError("AUTHORIZATION_NOT_FOUND", "Authorization not found.", 404)
        if auth.status == "REVOKED":
            return auth
        if auth.status != "ACTIVE":
            raise ConflictError("INVALID_AUTHORIZATION_TRANSITION", f"Cannot revoke authorization from {auth.status}.")
        payload = self.adapter.revoke_authorization(authorization_id)
        auth.status = "REVOKED"
        auth.revoked_at = payload["revoked_at"]
        self.audit.log("AUTHORIZATION_REVOKED", "Authorization", auth.id, summary="Mock authorization revoked", actor_id=actor_id)
        return auth

    def active_for(self, account_id: int, shop_id: int | None = None) -> Authorization | None:
        stmt = select(Authorization).where(Authorization.account_id == account_id, Authorization.status == "ACTIVE")
        if shop_id:
            stmt = stmt.where(Authorization.shop_id == shop_id)
        return self.db.scalars(stmt.order_by(Authorization.created_at.desc())).first()


class ContentAssetService:
    def __init__(self, db: Session):
        self.db = db
        self.audit = AuditService(db)

    def create_mock_asset(self, asset_type: str, prompt: str, model: str, actor_id: int) -> ContentAsset:
        from app.models import GenerationTask

        task = GenerationTask(task_type=asset_type, status="COMPLETED", prompt=prompt, model=model, completed_at=now())
        self.db.add(task)
        self.db.flush()
        ext = "mp4" if asset_type == "VIDEO" else "png"
        mime = "video/mp4" if asset_type == "VIDEO" else "image/png"
        asset = ContentAsset(
            asset_type=asset_type,
            filename=f"mock_generated_{asset_type.lower()}_{task.id}.{ext}",
            file_path=None,
            mime_type=mime,
            source="MOCK_SEED",
            generation_task_id=task.id,
            review_status="GENERATED",
            duration_seconds=12.0 if asset_type == "VIDEO" else None,
            width=1080,
            height=1920,
        )
        self.db.add(asset)
        self.db.flush()
        task.output_asset_id = asset.id
        self.audit.log("ASSET_GENERATED", "ContentAsset", asset.id, summary=f"Mock {asset_type} generated", actor_id=actor_id)
        return asset

    def submit_review(self, asset_id: int, actor_id: int) -> ContentAsset:
        asset = self.db.get(ContentAsset, asset_id)
        if not asset:
            raise AppError("ASSET_NOT_FOUND", "Content asset not found.", 404)
        if asset.review_status not in {"DRAFT", "GENERATED", "REJECTED"}:
            raise ConflictError("INVALID_REVIEW_TRANSITION", f"Cannot submit review from {asset.review_status}.")
        asset.review_status = "PENDING_REVIEW"
        self.audit.log("ASSET_SUBMITTED_REVIEW", "ContentAsset", asset.id, summary="Asset submitted for manual review", actor_id=actor_id)
        return asset


class ReviewService:
    def __init__(self, db: Session):
        self.db = db
        self.audit = AuditService(db)

    def approve(self, asset_id: int, checklist: dict, actor_id: int) -> ContentAsset:
        asset = self.db.get(ContentAsset, asset_id)
        if not asset:
            raise AppError("ASSET_NOT_FOUND", "Content asset not found.", 404)
        if asset.review_status != "PENDING_REVIEW":
            raise ConflictError("INVALID_REVIEW_TRANSITION", f"Cannot approve from {asset.review_status}.")
        missing = [key for key in REVIEW_CHECKS if not checklist.get(key)]
        if missing:
            raise AppError("REVIEW_CHECKLIST_INCOMPLETE", "All manual review checks must be confirmed.", 422, {"missing": missing})
        asset.review_status = "APPROVED"
        self.db.add(ReviewRecord(content_asset_id=asset.id, reviewer_id=actor_id, decision="APPROVED", checklist_json=to_json(checklist)))
        self.audit.log("ASSET_APPROVED", "ContentAsset", asset.id, summary="Manual review approved", actor_id=actor_id)
        return asset

    def reject(self, asset_id: int, reason: str, actor_id: int) -> ContentAsset:
        asset = self.db.get(ContentAsset, asset_id)
        if not asset:
            raise AppError("ASSET_NOT_FOUND", "Content asset not found.", 404)
        if asset.review_status != "PENDING_REVIEW":
            raise ConflictError("INVALID_REVIEW_TRANSITION", f"Cannot reject from {asset.review_status}.")
        if not reason.strip():
            raise AppError("REJECTION_REASON_REQUIRED", "Rejection reason is required.", 422)
        asset.review_status = "REJECTED"
        self.db.add(ReviewRecord(content_asset_id=asset.id, reviewer_id=actor_id, decision="REJECTED", checklist_json=to_json({}), rejection_reason=reason.strip()))
        self.audit.log("ASSET_REJECTED", "ContentAsset", asset.id, summary=f"Manual review rejected: {reason[:120]}", actor_id=actor_id)
        return asset


class PublishService:
    allowed = {
        "DRAFT": {"QUEUED"},
        "QUEUED": {"UPLOADING", "CANCELLED", "FAILED"},
        "UPLOADING": {"PROCESSING", "FAILED"},
        "PROCESSING": {"PUBLISHED", "FAILED"},
        "FAILED": {"QUEUED"},
    }

    def __init__(self, db: Session, adapter: MockTikTokAdapter | None = None):
        self.db = db
        self.adapter = adapter or MockTikTokAdapter()
        self.audit = AuditService(db)

    def create_task(self, payload: dict, actor_id: int) -> PublishTask:
        existing = self.db.scalar(select(PublishTask).where(PublishTask.idempotency_key == payload["idempotency_key"]))
        if existing:
            return existing
        asset = self.db.get(ContentAsset, int(payload["content_asset_id"]))
        account = self.db.get(TikTokAccount, int(payload["account_id"]))
        shop = self.db.get(TikTokShop, int(payload["shop_id"]))
        product = self.db.get(Product, int(payload["product_id"]))
        auth = self.db.get(Authorization, int(payload["authorization_id"]))
        self._validate_publish(asset, account, shop, product, auth, payload, actor_id)
        hashtags = normalize_hashtags(payload.get("hashtags", ""))
        task = PublishTask(
            idempotency_key=payload["idempotency_key"],
            content_asset_id=asset.id,
            account_id=account.id,
            shop_id=shop.id,
            product_id=product.id,
            authorization_id=auth.id,
            caption=payload["caption"].strip(),
            hashtags_json=to_json(hashtags),
            visibility=payload.get("visibility", "PUBLIC"),
            allow_comments=bool(payload.get("allow_comments", True)),
            commercial_content_declared=bool(payload.get("commercial_content_declared", False)),
            ai_content_declared=bool(payload.get("ai_content_declared", True)),
            scheduled_at=payload.get("scheduled_at"),
            submitted_by=actor_id,
            status="QUEUED",
        )
        self.db.add(task)
        self.db.flush()
        self.db.add(PublishStatusEvent(publish_task_id=task.id, from_status="DRAFT", to_status="QUEUED", reason="Manual final confirmation submitted", source="SYSTEM"))
        self.audit.log("PUBLISH_TASK_CREATED", "PublishTask", task.id, summary="Publish task queued for Mock TikTok processing", actor_id=actor_id)
        return task

    def _validate_publish(self, asset, account, shop, product, auth, payload: dict, actor_id: int) -> None:
        if not asset:
            raise AppError("ASSET_NOT_FOUND", "Content asset not found.", 404)
        if asset.asset_type != "VIDEO":
            raise AppError("ASSET_NOT_VIDEO", "Only VIDEO assets can be published.", 422)
        if asset.review_status != "APPROVED":
            raise AppError("CONTENT_NOT_APPROVED", "Content must be approved before publishing.", 422)
        if asset.file_path and not os.path.exists(asset.file_path):
            raise AppError("VIDEO_FILE_MISSING", "Video file does not exist.", 422)
        if not asset.file_path and asset.source != "MOCK_SEED":
            raise AppError("VIDEO_FILE_MISSING", "Video file does not exist.", 422)
        if not account or account.status != "ACTIVE":
            raise AppError("ACCOUNT_NOT_ACTIVE", "TikTok account is not active.", 422)
        if not auth:
            raise AppError("AUTHORIZATION_NOT_FOUND", "Authorization not found.", 404)
        if auth.status == "REVOKED":
            raise AppError("AUTHORIZATION_REVOKED", "TikTok authorization has been revoked.", 422)
        if auth.status != "ACTIVE":
            raise AppError("AUTHORIZATION_NOT_ACTIVE", "TikTok authorization is not active.", 422)
        if auth.expires_at <= datetime.utcnow():
            raise AppError("AUTHORIZATION_EXPIRED", "TikTok authorization has expired.", 422)
        if "video.publish" not in from_json(auth.scopes_json):
            raise AppError("MISSING_SCOPE", "Authorization is missing internal video.publish scope.", 422)
        if auth.account_id != account.id:
            raise AppError("AUTHORIZATION_ACCOUNT_MISMATCH", "Authorization does not belong to selected account.", 422)
        if not shop:
            raise AppError("SHOP_NOT_FOUND", "Shop not found.", 404)
        if auth.shop_id is None or auth.shop_id != shop.id:
            self.audit.log(
                "PUBLISH_TASK_CREATE_REJECTED",
                "PublishTask",
                "not_created",
                result="FAILED",
                summary=f"Authorization {auth.id} is not bound to selected shop {shop.id}",
                actor_id=actor_id,
            )
            self.db.commit()
            raise AppError("AUTHORIZATION_SHOP_MISMATCH", "The selected authorization is not bound to the selected shop.", 422)
        if not product:
            raise AppError("PRODUCT_NOT_FOUND", "Product not found.", 404)
        if product.shop_id != shop.id:
            raise AppError("PRODUCT_SHOP_MISMATCH", "Product does not belong to selected shop.", 422)
        if product.status != "ACTIVE":
            raise AppError("PRODUCT_NOT_ACTIVE", "Product is not active.", 422)
        if not product.allow_attachment:
            raise AppError("PRODUCT_ATTACHMENT_DISABLED", "Product cannot be attached.", 422)
        caption = payload.get("caption", "").strip()
        if not caption:
            raise AppError("CAPTION_REQUIRED", "Caption is required.", 422)
        if len(caption) > 2200:
            raise AppError("CAPTION_TOO_LONG", "Caption exceeds internal 2200 character limit.", 422)
        if payload.get("visibility", "PUBLIC") not in {"PUBLIC", "FRIENDS", "PRIVATE"}:
            raise AppError("INVALID_VISIBILITY", "Visibility is not supported by this prototype.", 422)
        if not payload.get("manual_final_confirmed"):
            raise AppError("MANUAL_CONFIRMATION_REQUIRED", "Manual final confirmation is required.", 422)

    def transition(self, task_id: int, to_status: str, actor_id: int, reason: str = "Mock state transition") -> PublishTask:
        task = self.db.get(PublishTask, task_id)
        if not task:
            raise AppError("PUBLISH_TASK_NOT_FOUND", "Publish task not found.", 404)
        if to_status not in self.allowed.get(task.status, set()):
            raise ConflictError("ILLEGAL_PUBLISH_STATUS_TRANSITION", f"Cannot transition PublishTask from {task.status} to {to_status}.")
        old = task.status
        task.status = to_status
        if to_status == "QUEUED" and old == "FAILED":
            task.retry_count += 1
            task.error_code = None
            task.error_message = None
        if to_status == "FAILED":
            task.error_code = "MOCK_PLATFORM_ERROR"
            task.error_message = reason
        if to_status == "PUBLISHED":
            payload = self.adapter.publish_success(task.id)
            task.platform_publish_id = payload["platform_publish_id"]
            task.platform_video_id = payload["platform_video_id"]
            task.published_at = payload["published_at"]
            existing_video = self.db.scalar(select(PlatformVideo).where(PlatformVideo.publish_task_id == task.id))
            if not existing_video:
                self.db.add(PlatformVideo(publish_task_id=task.id, account_id=task.account_id, platform_video_id=task.platform_video_id, published_at=task.published_at))
        if to_status == "UPLOADING":
            task.platform_publish_id = self.adapter.create_publish(task.id)["platform_publish_id"]
        self.db.add(PublishStatusEvent(publish_task_id=task.id, from_status=old, to_status=to_status, reason=reason, source="MOCK_TIKTOK_API"))
        self.audit.log("PUBLISH_STATUS_CHANGED", "PublishTask", task.id, summary=f"{old} -> {to_status}", actor_id=actor_id)
        return task

    def retry(self, task_id: int, actor_id: int) -> PublishTask:
        return self.transition(task_id, "QUEUED", actor_id, "Manual retry")

    def cancel(self, task_id: int, actor_id: int) -> PublishTask:
        return self.transition(task_id, "CANCELLED", actor_id, "Manual cancellation")


class PerformanceService:
    def __init__(self, db: Session, adapter: MockTikTokAdapter | None = None):
        self.db = db
        self.adapter = adapter or MockTikTokAdapter()
        self.audit = AuditService(db)

    @staticmethod
    def engagement_rate(views: int, likes: int, comments: int, shares: int) -> float | None:
        if views == 0:
            return None
        return (likes + comments + shares) / views

    def sync(self, platform_video_id: int, actor_id: int) -> PerformanceSnapshot:
        video = self.db.get(PlatformVideo, platform_video_id)
        if not video:
            raise AppError("PLATFORM_VIDEO_NOT_FOUND", "Platform video not found.", 404)
        if video.publish_task.status != "PUBLISHED":
            raise AppError("VIDEO_NOT_PUBLISHED", "Only published videos can sync performance.", 422)
        count = len(self.db.scalars(select(PerformanceSnapshot).where(PerformanceSnapshot.platform_video_id == video.id)).all())
        payload = self.adapter.sync_performance(video.id, count + 1)
        snapshot = PerformanceSnapshot(
            platform_video_id=video.id,
            views=payload["views"],
            likes=payload["likes"],
            comments=payload["comments"],
            shares=payload["shares"],
            engagement_rate=self.engagement_rate(payload["views"], payload["likes"], payload["comments"], payload["shares"]),
            captured_at=payload["captured_at"],
            source="MOCK_TIKTOK_API",
        )
        self.db.add(snapshot)
        sync_run = SyncRun(sync_type="PERFORMANCE", resource_type="PlatformVideo", resource_id=str(video.id), status="SUCCESS", processed_count=1, success_count=1, finished_at=now(), source="MOCK_TIKTOK_API")
        self.db.add(sync_run)
        self.audit.log("PERFORMANCE_SYNCED", "PlatformVideo", video.id, summary="Mock performance snapshot created", actor_id=actor_id)
        return snapshot


class DataDeletionService:
    def __init__(self, db: Session):
        self.db = db
        self.audit = AuditService(db)

    def delete_performance_for_account(self, account_id: int, actor_id: int, confirmed: bool) -> int:
        if not confirmed:
            raise AppError("SECOND_CONFIRMATION_REQUIRED", "Second confirmation is required.", 422)
        videos = self.db.scalars(select(PlatformVideo).where(PlatformVideo.account_id == account_id)).all()
        video_ids = [video.id for video in videos]
        deleted = 0
        if video_ids:
            snapshots = self.db.scalars(select(PerformanceSnapshot).where(PerformanceSnapshot.platform_video_id.in_(video_ids))).all()
            deleted = len(snapshots)
            for snapshot in snapshots:
                self.db.delete(snapshot)
            runs = self.db.scalars(select(SyncRun).where(SyncRun.sync_type == "PERFORMANCE", SyncRun.resource_id.in_([str(x) for x in video_ids]))).all()
            for run in runs:
                self.db.delete(run)
        self.audit.log("PERFORMANCE_DATA_DELETED", "TikTokAccount", account_id, summary=f"Deleted {deleted} performance snapshots; audit logs retained", actor_id=actor_id)
        return deleted
