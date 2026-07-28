from __future__ import annotations

import importlib
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

import app.services.core as core
from app.adapters.tiktok import MockTikTokAdapter
from app.db import SessionLocal
from app.models import AuditLog, Authorization, ContentAsset, PerformanceSnapshot, PlatformVideo, Product, PublishStatusEvent, PublishTask, TikTokAccount, TikTokShop
from app.seed import seed
from app.services.core import DataDeletionService, OperatorService, PerformanceService, PublishService, from_json, to_json


def test_application_can_start(client):
    assert client.get("/docs").status_code == 200


def test_database_can_initialize(client):
    with SessionLocal() as db:
        assert db.scalar(select(TikTokAccount)) is not None


def test_seed_is_idempotent(client):
    with SessionLocal() as db:
        before = len(db.scalars(select(TikTokAccount)).all())
    seed()
    with SessionLocal() as db:
        after = len(db.scalars(select(TikTokAccount)).all())
    assert before == after


@pytest.mark.parametrize("path", ["/dashboard", "/accounts", "/generate-image", "/generate-video"])
def test_key_pages_accessible(client, path):
    r = client.get(path)
    assert r.status_code == 200
    assert "Mock TikTok Environment" in r.text


def test_mock_authorization_creates_active_and_records_scopes(client):
    with SessionLocal() as db:
        account = db.scalar(select(TikTokAccount).where(TikTokAccount.username == "mock_active_creator"))
        shop = db.scalar(select(TikTokShop))
    r = client.post("/api/authorizations/mock/start", json={"account_id": account.id, "shop_id": shop.id, "scopes": ["profile.read", "video.publish"]})
    assert r.status_code == 200
    body = r.json()
    response_text = r.text
    assert body["status"] == "ACTIVE"
    assert "video.publish" in body["scopes"]
    assert "access_token_masked" in body
    assert "access_token_mock" not in response_text
    assert "refresh_token_mock" not in response_text


def test_authorization_revoke_blocks_publish(client):
    with SessionLocal() as db:
        auth = db.scalar(select(Authorization).where(Authorization.status == "ACTIVE", Authorization.scopes_json.like("%video.publish%")))
    assert client.post(f"/api/authorizations/{auth.id}/revoke").status_code == 200
    payload = valid_publish_payload(auth_id=auth.id)
    r = client.post("/api/publish-tasks", json=payload)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "AUTHORIZATION_REVOKED"


def test_expired_authorization_cannot_publish(client):
    with SessionLocal() as db:
        auth = db.scalar(select(Authorization).where(Authorization.access_token_mock == "mock_access_seed_expired_1234"))
    r = client.post("/api/publish-tasks", json=valid_publish_payload(auth_id=auth.id, account_id=auth.account_id))
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "AUTHORIZATION_EXPIRED"


def test_missing_scope_cannot_publish(client):
    with SessionLocal() as db:
        auth = db.scalar(select(Authorization).where(Authorization.access_token_mock == "mock_access_seed_readonly_1234"))
    r = client.post("/api/publish-tasks", json=valid_publish_payload(auth_id=auth.id))
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "MISSING_SCOPE"


@pytest.mark.parametrize("status", ["PENDING_REVIEW", "REJECTED"])
def test_unapproved_assets_cannot_publish(client, status):
    with SessionLocal() as db:
        asset = db.scalar(select(ContentAsset).where(ContentAsset.review_status == status, ContentAsset.asset_type == "VIDEO"))
    r = client.post("/api/publish-tasks", json=valid_publish_payload(asset_id=asset.id))
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "CONTENT_NOT_APPROVED"


def test_approved_video_can_create_publish_task(client):
    r = client.post("/api/publish-tasks", json=valid_publish_payload(key="new-approved-task"))
    assert r.status_code == 200
    assert r.json()["status"] == "QUEUED"


def test_image_asset_cannot_publish(client):
    with SessionLocal() as db:
        image = db.scalar(select(ContentAsset).where(ContentAsset.asset_type == "IMAGE"))
    r = client.post("/api/publish-tasks", json=valid_publish_payload(asset_id=image.id))
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "ASSET_NOT_VIDEO"


def test_inactive_product_cannot_attach(client):
    with SessionLocal() as db:
        product = db.scalar(select(Product).where(Product.status == "INACTIVE"))
    r = client.post("/api/publish-tasks", json=valid_publish_payload(product_id=product.id))
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "PRODUCT_NOT_ACTIVE"


def test_product_must_belong_to_shop(client):
    with SessionLocal() as db:
        product = db.scalar(select(Product).where(Product.sku == "SKU-OTHER-SHOP"))
    r = client.post("/api/publish-tasks", json=valid_publish_payload(product_id=product.id))
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "PRODUCT_SHOP_MISMATCH"


def test_attachment_disabled_product_cannot_attach(client):
    with SessionLocal() as db:
        product = db.scalar(select(Product).where(Product.allow_attachment == False))  # noqa: E712
    r = client.post("/api/publish-tasks", json=valid_publish_payload(product_id=product.id))
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "PRODUCT_ATTACHMENT_DISABLED"


def test_duplicate_idempotency_key_returns_existing_task(client):
    payload = valid_publish_payload(key="same-key")
    first = client.post("/api/publish-tasks", json=payload)
    second = client.post("/api/publish-tasks", json=payload)
    assert first.status_code == second.status_code == 200
    assert first.json()["id"] == second.json()["id"]


def test_publish_task_legal_transitions(client):
    r = client.post("/api/publish-tasks", json=valid_publish_payload(key="state-ok"))
    task_id = r.json()["id"]
    for status in ["UPLOADING", "PROCESSING", "PUBLISHED"]:
        rr = client.post(f"/dev/mock/publish-tasks/{task_id}/advance", data={"to_status": status})
        assert rr.status_code == 200
        assert rr.json()["status"] == status


def test_illegal_transition_returns_409(client):
    r = client.post("/api/publish-tasks", json=valid_publish_payload(key="state-bad"))
    task_id = r.json()["id"]
    rr = client.post(f"/dev/mock/publish-tasks/{task_id}/advance", data={"to_status": "PUBLISHED"})
    assert rr.status_code == 409
    assert rr.json()["error"]["code"] == "ILLEGAL_PUBLISH_STATUS_TRANSITION"


def test_queued_cannot_directly_publish(client):
    r = client.post("/api/publish-tasks", json=valid_publish_payload(key="queued-direct"))
    rr = client.post(f"/dev/mock/publish-tasks/{r.json()['id']}/advance", data={"to_status": "PUBLISHED"})
    assert rr.status_code == 409


def test_failed_can_retry_to_queued(client):
    r = client.post("/api/publish-tasks", json=valid_publish_payload(key="retry-ok"))
    task_id = r.json()["id"]
    assert client.post(f"/dev/mock/publish-tasks/{task_id}/fail").status_code == 200
    retry = client.post(f"/api/publish-tasks/{task_id}/retry")
    assert retry.status_code == 200
    assert retry.json()["status"] == "QUEUED"


def test_published_cannot_retry(client):
    r = client.post("/api/publish-tasks", json=valid_publish_payload(key="retry-no"))
    task_id = r.json()["id"]
    for status in ["UPLOADING", "PROCESSING", "PUBLISHED"]:
        client.post(f"/dev/mock/publish-tasks/{task_id}/advance", data={"to_status": status})
    retry = client.post(f"/api/publish-tasks/{task_id}/retry")
    assert retry.status_code == 409


def test_only_published_video_can_sync_performance(client):
    with SessionLocal() as db:
        task = db.scalar(select(PublishTask).where(PublishTask.status == "QUEUED"))
        fake = PlatformVideo(publish_task_id=task.id, account_id=task.account_id, platform_video_id="mock_unpublished", published_at=datetime.utcnow(), source="MOCK_TIKTOK_API")
        db.add(fake)
        db.commit()
        vid = fake.id
    r = client.post(f"/api/platform-videos/{vid}/sync-performance")
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VIDEO_NOT_PUBLISHED"


def test_performance_snapshot_history_and_formula(client):
    video_id = published_video_id()
    before = client.get(f"/api/platform-videos/{video_id}/performance").json()
    assert client.post(f"/api/platform-videos/{video_id}/sync-performance").status_code == 200
    after = client.get(f"/api/platform-videos/{video_id}/performance").json()
    assert len(after) == len(before) + 1
    latest = after[-1]
    assert latest["engagement_rate"] == pytest.approx((latest["likes"] + latest["comments"] + latest["shares"]) / latest["views"])


def test_views_zero_engagement_rate_none():
    assert PerformanceService.engagement_rate(0, 1, 1, 1) is None


def test_unavailable_metrics_not_displayed_as_zero(client):
    video_id = published_video_id()
    r = client.get(f"/videos/{video_id}/performance")
    assert "当前权限或接口未接入" in r.text
    assert "暂不可获取" in r.text or "SYSTEM_CALCULATED" in r.text


def test_data_deletion_deletes_snapshots_not_audit(client):
    with SessionLocal() as db:
        video = db.scalar(select(PlatformVideo))
        account_id = video.account_id
        before_audit = len(db.scalars(select(AuditLog)).all())
    r = client.post(f"/api/accounts/{account_id}/delete-performance-data", json={"confirmed": True})
    assert r.status_code == 200
    with SessionLocal() as db:
        video_ids = [v.id for v in db.scalars(select(PlatformVideo).where(PlatformVideo.account_id == account_id))]
        assert len(db.scalars(select(PerformanceSnapshot).where(PerformanceSnapshot.platform_video_id.in_(video_ids))).all()) == 0
        assert len(db.scalars(select(AuditLog)).all()) >= before_audit


def test_dev_mock_routes_disabled(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("ENABLE_DEV_CONTROLS", "false")
    import app.main as main
    disabled_app = main.create_app()
    from fastapi.testclient import TestClient
    with TestClient(disabled_app) as c:
        assert c.post("/dev/mock/publish-tasks/1/advance").status_code == 404


def test_audit_log_does_not_contain_full_mock_token(client):
    with SessionLocal() as db:
        summaries = "\n".join(log.summary for log in db.scalars(select(AuditLog)))
    assert "mock_access_seed_active_1234" not in summaries


def test_authorization_api_returns_safe_schema_and_masked_tokens(client):
    with SessionLocal() as db:
        auth = db.scalar(select(Authorization).where(Authorization.access_token_mock == "mock_access_seed_active_1234"))
        auth.refresh_token_mock = "mock_refresh_secret_should_not_leave_db_9876"
        db.commit()
        token = auth.access_token_mock
        refresh = auth.refresh_token_mock

    r = client.get("/api/authorizations")

    assert r.status_code == 200
    response_text = r.text
    body = r.json()
    assert body
    first = next(item for item in body if item["id"] == auth.id)
    assert set(first) == {
        "id",
        "account_id",
        "shop_id",
        "provider",
        "status",
        "scopes",
        "expires_at",
        "revoked_at",
        "last_verified_at",
        "created_at",
        "updated_at",
        "access_token_masked",
    }
    assert "access_token_mock" not in response_text
    assert "refresh_token_mock" not in response_text
    assert "_sa_instance_state" not in response_text
    assert token not in response_text
    assert refresh not in response_text
    assert first["access_token_masked"] == "mock_access_****1234"
    assert first["access_token_masked"] != token

    with SessionLocal() as db:
        summaries = "\n".join(log.summary for log in db.scalars(select(AuditLog)))
    assert token not in summaries
    assert refresh not in summaries


def test_authorization_api_masks_short_token_without_returning_original(client):
    with SessionLocal() as db:
        auth = db.scalar(select(Authorization).where(Authorization.status == "ACTIVE"))
        auth.access_token_mock = "abc"
        db.commit()
        auth_id = auth.id

    r = client.get("/api/authorizations")

    assert r.status_code == 200
    item = next(row for row in r.json() if row["id"] == auth_id)
    assert item["access_token_masked"] == "****"
    assert item["access_token_masked"] != "abc"
    assert "abc" not in r.text


def test_authorization_detail_page_only_displays_masked_token(client):
    with SessionLocal() as db:
        auth = db.scalar(select(Authorization).where(Authorization.access_token_mock == "mock_access_seed_active_1234"))

    r = client.get(f"/accounts/{auth.account_id}")

    assert r.status_code == 200
    assert "mock_access_seed_active_1234" not in r.text
    assert "mock_access_****1234" in r.text


def test_authorization_shop_mismatch_rejects_without_publish_side_effects(client, monkeypatch):
    calls = {"create_publish": 0, "publish_success": 0}

    class SpyAdapter(MockTikTokAdapter):
        def create_publish(self, task_id: int):
            calls["create_publish"] += 1
            return super().create_publish(task_id)

        def publish_success(self, task_id: int):
            calls["publish_success"] += 1
            return super().publish_success(task_id)

    monkeypatch.setattr(core, "MockTikTokAdapter", SpyAdapter)
    with SessionLocal() as db:
        shop_b = db.scalar(select(TikTokShop).where(TikTokShop.platform_shop_id == "mock_shop_uk_001"))
        product_b = db.scalar(select(Product).where(Product.sku == "SKU-OTHER-SHOP"))
        auth_a = db.scalar(select(Authorization).where(Authorization.access_token_mock == "mock_access_seed_active_1234"))
        before_tasks = len(db.scalars(select(PublishTask)).all())
        before_events = len(db.scalars(select(PublishStatusEvent)).all())
        before_videos = len(db.scalars(select(PlatformVideo)).all())
        before_audits = len(db.scalars(select(AuditLog)).all())

    r = client.post(
        "/api/publish-tasks",
        json=valid_publish_payload(
            key="mismatch-shop",
            shop_id=shop_b.id,
            product_id=product_b.id,
            auth_id=auth_a.id,
        ),
    )

    assert r.status_code == 422
    assert r.json()["error"]["code"] == "AUTHORIZATION_SHOP_MISMATCH"
    assert "mock_access_seed_active_1234" not in r.text
    assert "traceback" not in r.text.lower()
    assert calls == {"create_publish": 0, "publish_success": 0}
    with SessionLocal() as db:
        assert len(db.scalars(select(PublishTask)).all()) == before_tasks
        assert len(db.scalars(select(PublishStatusEvent)).all()) == before_events
        assert len(db.scalars(select(PlatformVideo)).all()) == before_videos
        audits = db.scalars(select(AuditLog).order_by(AuditLog.id)).all()
        assert len(audits) == before_audits + 1
        failed = audits[-1]
        assert failed.action == "PUBLISH_TASK_CREATE_REJECTED"
        assert failed.resource_type == "PublishTask"
        assert failed.result == "FAILED"
        assert "mock_access_seed_active_1234" not in failed.summary


def test_authorization_without_shop_is_rejected_and_audited(client):
    with SessionLocal() as db:
        account = db.scalar(select(TikTokAccount).where(TikTokAccount.username == "mock_active_creator"))
        auth = Authorization(
            account_id=account.id,
            shop_id=None,
            provider="MOCK_TIKTOK",
            status="ACTIVE",
            scopes_json=to_json(["profile.read", "video.publish"]),
            access_token_mock="mock_access_unbound_1234",
            refresh_token_mock="mock_refresh_unbound_9876",
            expires_at=datetime.utcnow() + timedelta(days=30),
            last_verified_at=datetime.utcnow(),
        )
        db.add(auth)
        db.commit()
        auth_id = auth.id
        before_tasks = len(db.scalars(select(PublishTask)).all())
        before_events = len(db.scalars(select(PublishStatusEvent)).all())
        before_audits = len(db.scalars(select(AuditLog)).all())

    r = client.post("/api/publish-tasks", json=valid_publish_payload(key="unbound-auth", auth_id=auth_id))

    assert r.status_code == 422
    assert r.json()["error"]["code"] == "AUTHORIZATION_SHOP_MISMATCH"
    with SessionLocal() as db:
        assert len(db.scalars(select(PublishTask)).all()) == before_tasks
        assert len(db.scalars(select(PublishStatusEvent)).all()) == before_events
        audits = db.scalars(select(AuditLog).order_by(AuditLog.id)).all()
        assert len(audits) == before_audits + 1
        assert audits[-1].result == "FAILED"
        assert "mock_access_unbound_1234" not in audits[-1].summary


def test_same_shop_authorization_still_creates_queued_task(client):
    r = client.post("/api/publish-tasks", json=valid_publish_payload(key="same-shop-ok"))

    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "QUEUED"
    with SessionLocal() as db:
        task = db.get(PublishTask, body["id"])
        assert task is not None
        assert task.status == "QUEUED"


def test_create_test_product_persists_audit_log_with_product_id(client):
    with SessionLocal() as db:
        before_products = len(db.scalars(select(Product)).all())
        before_audits = len(db.scalars(select(AuditLog)).all())

    r = client.post("/products", follow_redirects=False)

    assert r.status_code == 303
    with SessionLocal() as db:
        products = db.scalars(select(Product).order_by(Product.id)).all()
        audits = db.scalars(select(AuditLog).order_by(AuditLog.id)).all()
        assert len(products) == before_products + 1
        assert len(audits) == before_audits + 1
        product = products[-1]
        audit = audits[-1]
        assert audit.action == "PRODUCT_CREATED"
        assert audit.resource_type == "Product"
        assert audit.resource_id == str(product.id)
        assert audit.result == "SUCCESS"
        assert "mock_access_" not in audit.summary
        assert "mock_refresh_" not in audit.summary


def test_create_test_product_failure_does_not_create_success_audit(client):
    with SessionLocal() as db:
        for shop in db.scalars(select(TikTokShop)).all():
            db.delete(shop)
        db.commit()
        before_success = len(db.scalars(select(AuditLog).where(AuditLog.action == "PRODUCT_CREATED", AuditLog.result == "SUCCESS")).all())

    r = client.post("/products", follow_redirects=False)

    assert r.status_code == 422
    with SessionLocal() as db:
        after_success = len(db.scalars(select(AuditLog).where(AuditLog.action == "PRODUCT_CREATED", AuditLog.result == "SUCCESS")).all())
        assert after_success == before_success


def test_products_page_still_accessible(client):
    r = client.get("/products")

    assert r.status_code == 200
    assert "商品中心" in r.text


def test_dev_advance_missing_task_returns_404_without_side_effects(client):
    with SessionLocal() as db:
        before_events = len(db.scalars(select(PublishStatusEvent)).all())
        before_videos = len(db.scalars(select(PlatformVideo)).all())

    r = client.post("/dev/mock/publish-tasks/999999/advance")

    assert r.status_code == 404
    assert r.json()["error"]["code"] == "PUBLISH_TASK_NOT_FOUND"
    assert "traceback" not in r.text.lower()
    with SessionLocal() as db:
        assert len(db.scalars(select(PublishStatusEvent)).all()) == before_events
        assert len(db.scalars(select(PlatformVideo)).all()) == before_videos


def test_dev_advance_queued_task_still_enters_uploading_and_records_event(client):
    r = client.post("/api/publish-tasks", json=valid_publish_payload(key="advance-default"))
    task_id = r.json()["id"]
    with SessionLocal() as db:
        before_events = len(db.scalars(select(PublishStatusEvent).where(PublishStatusEvent.publish_task_id == task_id)).all())

    rr = client.post(f"/dev/mock/publish-tasks/{task_id}/advance")

    assert rr.status_code == 200
    assert rr.json()["status"] == "UPLOADING"
    with SessionLocal() as db:
        task = db.get(PublishTask, task_id)
        events = db.scalars(select(PublishStatusEvent).where(PublishStatusEvent.publish_task_id == task_id)).all()
        assert task.status == "UPLOADING"
        assert task.platform_publish_id is not None
        assert len(events) == before_events + 1


def test_dev_mock_routes_disabled_no_database_side_effects(monkeypatch):
    with SessionLocal() as db:
        before_events = len(db.scalars(select(PublishStatusEvent)).all())
        before_videos = len(db.scalars(select(PlatformVideo)).all())
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("ENABLE_DEV_CONTROLS", "false")
    import app.main as main
    disabled_app = main.create_app()
    from fastapi.testclient import TestClient

    with TestClient(disabled_app) as c:
        r = c.post("/dev/mock/publish-tasks/1/advance")

    assert r.status_code == 404
    with SessionLocal() as db:
        assert len(db.scalars(select(PublishStatusEvent)).all()) == before_events
        assert len(db.scalars(select(PlatformVideo)).all()) == before_videos


def test_review_submit_approve_reject_flow(client):
    with SessionLocal() as db:
        generated = ContentAsset(asset_type="VIDEO", filename="review_flow.mp4", file_path=None, mime_type="video/mp4", source="MOCK_SEED", review_status="GENERATED")
        db.add(generated)
        db.commit()
        asset_id = generated.id
    assert client.post(f"/api/content-assets/{asset_id}/submit-review").status_code == 200
    checklist = {key: True for key in ["visual_quality_checked", "brand_text_checked", "product_match_checked", "copyright_checked", "account_fit_checked", "no_auto_publish_checked"]}
    assert client.post(f"/api/content-assets/{asset_id}/approve", json={"checklist": checklist}).status_code == 200


def valid_publish_payload(**overrides):
    with SessionLocal() as db:
        asset = db.scalar(select(ContentAsset).where(ContentAsset.asset_type == "VIDEO", ContentAsset.review_status == "APPROVED"))
        account = db.scalar(select(TikTokAccount).where(TikTokAccount.username == "mock_active_creator"))
        shop = db.scalar(select(TikTokShop).where(TikTokShop.platform_shop_id == "mock_shop_us_001"))
        product = db.scalar(select(Product).where(Product.sku == "SKU-ACTIVE"))
        auth = db.scalar(select(Authorization).where(Authorization.access_token_mock == "mock_access_seed_active_1234"))
    payload = {
        "idempotency_key": overrides.pop("key", "test-key"),
        "content_asset_id": overrides.pop("asset_id", asset.id),
        "account_id": overrides.pop("account_id", account.id),
        "shop_id": overrides.pop("shop_id", shop.id),
        "product_id": overrides.pop("product_id", product.id),
        "authorization_id": overrides.pop("auth_id", auth.id),
        "caption": "Valid caption",
        "hashtags": "#mock #ops",
        "visibility": "PUBLIC",
        "allow_comments": True,
        "commercial_content_declared": False,
        "ai_content_declared": True,
        "manual_final_confirmed": True,
    }
    payload.update(overrides)
    return payload


def published_video_id() -> int:
    with SessionLocal() as db:
        return db.scalar(select(PlatformVideo)).id
