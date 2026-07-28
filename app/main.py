from __future__ import annotations

import json
import uuid
from datetime import datetime

from fastapi import Depends, FastAPI, Form, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db, init_db
from app.errors import AppError
from app.models import (
    AuditLog,
    Authorization,
    ContentAsset,
    PerformanceSnapshot,
    PlatformVideo,
    Product,
    PublishStatusEvent,
    PublishTask,
    ReviewRecord,
    SyncRun,
    TikTokAccount,
    TikTokShop,
)
from app.services.core import (
    AuthorizationService,
    ContentAssetService,
    DataDeletionService,
    INTERNAL_SCOPES,
    OperatorService,
    PerformanceService,
    PublishService,
    REVIEW_CHECKS,
    ReviewService,
    from_json,
    mask_token,
    normalize_hashtags,
)
from app.schemas import AuthorizationResponse
from app.services.audit import AuditService

templates = Jinja2Templates(directory="app/templates")
templates.env.filters["json_loads"] = from_json
templates.env.filters["mask_token"] = mask_token


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="TikTok Operations Studio Reference", version="0.1.0")
    app.mount("/static", StaticFiles(directory="app/static"), name="static")

    @app.on_event("startup")
    def _startup() -> None:
        init_db()

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError):
        request_id = request.headers.get("x-request-id", str(uuid.uuid4()))
        payload = {"error": {"code": exc.code, "message": exc.message, "details": exc.details, "request_id": request_id}}
        if request.url.path.startswith("/api/") or request.url.path.startswith("/dev/"):
            return JSONResponse(payload, status_code=exc.status_code)
        return templates.TemplateResponse("error.html", {"request": request, **payload, "settings": settings}, status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError):
        request_id = request.headers.get("x-request-id", str(uuid.uuid4()))
        payload = {"error": {"code": "VALIDATION_ERROR", "message": "Request validation failed.", "details": jsonable_encoder(exc.errors()), "request_id": request_id}}
        return JSONResponse(payload, status_code=422)

    def current_operator(db: Session):
        return OperatorService(db).current(settings.default_operator_name, settings.default_operator_email)

    def render(request: Request, name: str, context: dict, status_code: int = 200):
        context.setdefault("settings", settings)
        context.setdefault("mock_notice", "当前为接口接入参考样机，未连接真实 TikTok API")
        return templates.TemplateResponse(name, {"request": request, **context}, status_code=status_code)

    @app.get("/", response_class=HTMLResponse)
    @app.get("/dashboard", response_class=HTMLResponse)
    def dashboard(request: Request, db: Session = Depends(get_db)):
        counts = {
            "pending_review": db.scalar(select(func.count()).select_from(ContentAsset).where(ContentAsset.review_status == "PENDING_REVIEW")),
            "approved": db.scalar(select(func.count()).select_from(ContentAsset).where(ContentAsset.review_status == "APPROVED")),
            "queued": db.scalar(select(func.count()).select_from(PublishTask).where(PublishTask.status == "QUEUED")),
            "processing": db.scalar(select(func.count()).select_from(PublishTask).where(PublishTask.status.in_(["UPLOADING", "PROCESSING"]))),
            "failed": db.scalar(select(func.count()).select_from(PublishTask).where(PublishTask.status == "FAILED")),
            "expiring_auth": db.scalar(select(func.count()).select_from(Authorization).where(Authorization.status == "ACTIVE")),
        }
        recent_tasks = db.scalars(select(PublishTask).order_by(PublishTask.created_at.desc()).limit(5)).all()
        recent_syncs = db.scalars(select(SyncRun).order_by(SyncRun.started_at.desc()).limit(5)).all()
        return render(request, "dashboard.html", {"counts": counts, "recent_tasks": recent_tasks, "recent_syncs": recent_syncs})

    @app.get("/generate-image", response_class=HTMLResponse)
    def generate_image_page(request: Request):
        return render(request, "generate.html", {"asset_type": "IMAGE", "title": "生成图片"})

    @app.post("/generate-image")
    def generate_image(prompt: str = Form("Mock image prompt"), db: Session = Depends(get_db)):
        actor = current_operator(db)
        asset = ContentAssetService(db).create_mock_asset("IMAGE", prompt, "mock-image-generator", actor.id)
        db.commit()
        return RedirectResponse(f"/assets/{asset.id}", status_code=303)

    @app.get("/generate-video", response_class=HTMLResponse)
    def generate_video_page(request: Request):
        return render(request, "generate.html", {"asset_type": "VIDEO", "title": "生成视频"})

    @app.post("/generate-video")
    def generate_video(prompt: str = Form("Mock video prompt"), db: Session = Depends(get_db)):
        actor = current_operator(db)
        asset = ContentAssetService(db).create_mock_asset("VIDEO", prompt, "mock-video-generator", actor.id)
        db.commit()
        return RedirectResponse(f"/assets/{asset.id}", status_code=303)

    @app.get("/accounts", response_class=HTMLResponse)
    def accounts(request: Request, db: Session = Depends(get_db)):
        rows = db.scalars(select(TikTokAccount).order_by(TikTokAccount.id)).all()
        auths = db.scalars(select(Authorization).order_by(Authorization.created_at.desc())).all()
        auth_by_account = {}
        for auth in auths:
            auth_by_account.setdefault(auth.account_id, auth)
        return render(request, "accounts.html", {"accounts": rows, "auth_by_account": auth_by_account})

    @app.get("/accounts/{account_id}", response_class=HTMLResponse)
    def account_detail(account_id: int, request: Request, db: Session = Depends(get_db)):
        account = db.get(TikTokAccount, account_id)
        auths = db.scalars(select(Authorization).where(Authorization.account_id == account_id).order_by(Authorization.created_at.desc())).all()
        return render(request, "account_detail.html", {"account": account, "auths": auths})

    @app.get("/mock-tiktok/authorize", response_class=HTMLResponse)
    def mock_authorize_page(request: Request, db: Session = Depends(get_db)):
        return render(request, "mock_authorize.html", {"accounts": db.scalars(select(TikTokAccount)).all(), "shops": db.scalars(select(TikTokShop)).all(), "scopes": INTERNAL_SCOPES})

    @app.post("/mock-tiktok/authorize")
    def mock_authorize(account_id: int = Form(...), shop_id: int | None = Form(None), scopes: list[str] = Form([]), db: Session = Depends(get_db)):
        actor = current_operator(db)
        auth = AuthorizationService(db).create_mock_authorization(account_id, shop_id, scopes, actor.id)
        db.commit()
        return RedirectResponse(f"/accounts/{auth.account_id}", status_code=303)

    @app.post("/authorizations/{authorization_id}/revoke")
    def revoke_authorization(authorization_id: int, db: Session = Depends(get_db)):
        actor = current_operator(db)
        auth = AuthorizationService(db).revoke(authorization_id, actor.id)
        db.commit()
        return RedirectResponse(f"/accounts/{auth.account_id}", status_code=303)

    @app.get("/shops", response_class=HTMLResponse)
    def shops_redirect():
        return RedirectResponse("/accounts", status_code=303)

    @app.get("/products", response_class=HTMLResponse)
    def products(request: Request, db: Session = Depends(get_db)):
        return render(request, "products.html", {"products": db.scalars(select(Product).order_by(Product.id)).all()})

    @app.post("/products")
    def create_test_product(db: Session = Depends(get_db)):
        shop = db.scalars(select(TikTokShop)).first()
        if not shop:
            raise AppError("SHOP_NOT_FOUND", "Create a shop before products.", 422)
        product = Product(shop_id=shop.id, name="Mock 新商品", sku=f"MOCK-{uuid.uuid4().hex[:6]}", platform_product_id=f"mock_product_{uuid.uuid4().hex[:8]}", market=shop.market, status="ACTIVE", allow_attachment=True, source="MOCK_SEED")
        db.add(product)
        db.flush()
        AuditService(db).log("PRODUCT_CREATED", "Product", product.id, result="SUCCESS", summary="Mock test product created")
        db.commit()
        return RedirectResponse("/products", status_code=303)

    @app.get("/products/{product_id}", response_class=HTMLResponse)
    def product_detail(product_id: int, request: Request, db: Session = Depends(get_db)):
        return render(request, "product_detail.html", {"product": db.get(Product, product_id)})

    @app.get("/assets", response_class=HTMLResponse)
    def assets(request: Request, type: str | None = None, review_status: str | None = None, db: Session = Depends(get_db)):
        stmt = select(ContentAsset)
        if type:
            stmt = stmt.where(ContentAsset.asset_type == type)
        if review_status:
            stmt = stmt.where(ContentAsset.review_status == review_status)
        return render(request, "assets.html", {"assets": db.scalars(stmt.order_by(ContentAsset.created_at.desc())).all()})

    @app.get("/assets/{asset_id}", response_class=HTMLResponse)
    def asset_detail(asset_id: int, request: Request, db: Session = Depends(get_db)):
        reviews = db.scalars(select(ReviewRecord).where(ReviewRecord.content_asset_id == asset_id).order_by(ReviewRecord.created_at.desc())).all()
        tasks = db.scalars(select(PublishTask).where(PublishTask.content_asset_id == asset_id).order_by(PublishTask.created_at.desc())).all()
        return render(request, "asset_detail.html", {"asset": db.get(ContentAsset, asset_id), "reviews": reviews, "tasks": tasks})

    @app.post("/assets/{asset_id}/submit-review")
    def submit_review(asset_id: int, db: Session = Depends(get_db)):
        actor = current_operator(db)
        ContentAssetService(db).submit_review(asset_id, actor.id)
        db.commit()
        return RedirectResponse(f"/assets/{asset_id}/review", status_code=303)

    @app.get("/assets/{asset_id}/review", response_class=HTMLResponse)
    def review_page(asset_id: int, request: Request, db: Session = Depends(get_db)):
        return render(request, "review.html", {"asset": db.get(ContentAsset, asset_id), "checks": REVIEW_CHECKS})

    @app.post("/assets/{asset_id}/approve")
    async def approve_asset(asset_id: int, request: Request, db: Session = Depends(get_db)):
        actor = current_operator(db)
        form = await request.form()
        checklist = {key: form.get(key) == "on" for key in REVIEW_CHECKS}
        ReviewService(db).approve(asset_id, checklist, actor.id)
        db.commit()
        return RedirectResponse(f"/assets/{asset_id}", status_code=303)

    @app.post("/assets/{asset_id}/reject")
    def reject_asset(asset_id: int, reason: str = Form(...), db: Session = Depends(get_db)):
        actor = current_operator(db)
        ReviewService(db).reject(asset_id, reason, actor.id)
        db.commit()
        return RedirectResponse(f"/assets/{asset_id}", status_code=303)

    @app.get("/publish", response_class=HTMLResponse)
    def publish_assets(request: Request, db: Session = Depends(get_db)):
        approved = db.scalars(select(ContentAsset).where(ContentAsset.review_status == "APPROVED", ContentAsset.asset_type == "VIDEO")).all()
        return render(request, "publish_assets.html", {"assets": approved})

    @app.get("/publish/{asset_id}", response_class=HTMLResponse)
    def publish_config(asset_id: int, request: Request, db: Session = Depends(get_db)):
        return render(
            request,
            "publish_config.html",
            {
                "asset": db.get(ContentAsset, asset_id),
                "accounts": db.scalars(select(TikTokAccount).where(TikTokAccount.status == "ACTIVE")).all(),
                "shops": db.scalars(select(TikTokShop).where(TikTokShop.status == "ACTIVE")).all(),
                "products": db.scalars(select(Product).where(Product.status == "ACTIVE", Product.allow_attachment == True)).all(),  # noqa: E712
                "authorizations": db.scalars(select(Authorization).where(Authorization.status == "ACTIVE")).all(),
            },
        )

    @app.post("/publish-tasks")
    def create_publish_task(
        content_asset_id: int = Form(...),
        account_id: int = Form(...),
        shop_id: int = Form(...),
        product_id: int = Form(...),
        authorization_id: int = Form(...),
        caption: str = Form(...),
        hashtags: str = Form(""),
        visibility: str = Form("PUBLIC"),
        allow_comments: bool = Form(False),
        commercial_content_declared: bool = Form(False),
        ai_content_declared: bool = Form(False),
        manual_final_confirmed: bool = Form(False),
        idempotency_key: str = Form(""),
        db: Session = Depends(get_db),
    ):
        actor = current_operator(db)
        task = PublishService(db).create_task(
            {
                "idempotency_key": idempotency_key or str(uuid.uuid4()),
                "content_asset_id": content_asset_id,
                "account_id": account_id,
                "shop_id": shop_id,
                "product_id": product_id,
                "authorization_id": authorization_id,
                "caption": caption,
                "hashtags": hashtags,
                "visibility": visibility,
                "allow_comments": allow_comments,
                "commercial_content_declared": commercial_content_declared,
                "ai_content_declared": ai_content_declared,
                "manual_final_confirmed": manual_final_confirmed,
            },
            actor.id,
        )
        db.commit()
        return RedirectResponse(f"/publish-tasks/{task.id}", status_code=303)

    @app.get("/publish-tasks", response_class=HTMLResponse)
    def publish_tasks(request: Request, status: str | None = None, db: Session = Depends(get_db)):
        stmt = select(PublishTask)
        if status:
            stmt = stmt.where(PublishTask.status == status)
        return render(request, "publish_tasks.html", {"tasks": db.scalars(stmt.order_by(PublishTask.created_at.desc())).all()})

    @app.get("/publish-tasks/{task_id}", response_class=HTMLResponse)
    def publish_task_detail(task_id: int, request: Request, db: Session = Depends(get_db)):
        task = db.get(PublishTask, task_id)
        events = db.scalars(select(PublishStatusEvent).where(PublishStatusEvent.publish_task_id == task_id).order_by(PublishStatusEvent.created_at)).all()
        video = db.scalar(select(PlatformVideo).where(PlatformVideo.publish_task_id == task_id))
        return render(request, "publish_task_detail.html", {"task": task, "events": events, "video": video})

    @app.post("/publish-tasks/{task_id}/retry")
    def retry_task(task_id: int, db: Session = Depends(get_db)):
        actor = current_operator(db)
        PublishService(db).retry(task_id, actor.id)
        db.commit()
        return RedirectResponse(f"/publish-tasks/{task_id}", status_code=303)

    @app.post("/publish-tasks/{task_id}/cancel")
    def cancel_task(task_id: int, db: Session = Depends(get_db)):
        actor = current_operator(db)
        PublishService(db).cancel(task_id, actor.id)
        db.commit()
        return RedirectResponse(f"/publish-tasks/{task_id}", status_code=303)

    @app.get("/videos/{video_id}/performance", response_class=HTMLResponse)
    def video_performance(video_id: int, request: Request, db: Session = Depends(get_db)):
        video = db.get(PlatformVideo, video_id)
        snapshots = db.scalars(select(PerformanceSnapshot).where(PerformanceSnapshot.platform_video_id == video_id).order_by(PerformanceSnapshot.captured_at.desc())).all()
        return render(request, "performance.html", {"video": video, "snapshots": snapshots})

    @app.post("/videos/{video_id}/sync-performance")
    def sync_performance(video_id: int, db: Session = Depends(get_db)):
        actor = current_operator(db)
        PerformanceService(db).sync(video_id, actor.id)
        db.commit()
        return RedirectResponse(f"/videos/{video_id}/performance", status_code=303)

    @app.get("/sync-runs", response_class=HTMLResponse)
    def sync_runs(request: Request, db: Session = Depends(get_db)):
        return render(request, "sync_runs.html", {"runs": db.scalars(select(SyncRun).order_by(SyncRun.started_at.desc())).all()})

    @app.get("/audit-logs", response_class=HTMLResponse)
    def audit_logs(request: Request, db: Session = Depends(get_db)):
        return render(request, "audit_logs.html", {"logs": db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(200)).all()})

    @app.get("/data-and-authorization", response_class=HTMLResponse)
    def data_and_authorization(request: Request, db: Session = Depends(get_db)):
        return render(request, "data_authorization.html", {"accounts": db.scalars(select(TikTokAccount)).all(), "auths": db.scalars(select(Authorization)).all()})

    @app.post("/data-and-authorization/{account_id}/delete-performance-data")
    def delete_performance_data(account_id: int, confirmed: bool = Form(False), db: Session = Depends(get_db)):
        actor = current_operator(db)
        DataDeletionService(db).delete_performance_for_account(account_id, actor.id, confirmed)
        db.commit()
        return RedirectResponse("/data-and-authorization", status_code=303)

    def serialize(obj):
        return jsonable_encoder(obj)

    def serialize_authorization(auth: Authorization) -> dict:
        return AuthorizationResponse(
            id=auth.id,
            account_id=auth.account_id,
            shop_id=auth.shop_id,
            provider=auth.provider,
            status=auth.status,
            scopes=from_json(auth.scopes_json),
            expires_at=auth.expires_at,
            revoked_at=auth.revoked_at,
            last_verified_at=auth.last_verified_at,
            created_at=auth.created_at,
            updated_at=auth.updated_at,
            access_token_masked=mask_token(auth.access_token_mock),
        ).model_dump(mode="json")

    @app.get("/api/accounts")
    def api_accounts(db: Session = Depends(get_db)):
        return db.scalars(select(TikTokAccount)).all()

    @app.get("/api/authorizations", response_model=list[AuthorizationResponse])
    def api_authorizations(db: Session = Depends(get_db)):
        return [serialize_authorization(auth) for auth in db.scalars(select(Authorization)).all()]

    @app.post("/api/authorizations/mock/start")
    def api_mock_auth(payload: dict, db: Session = Depends(get_db)):
        actor = current_operator(db)
        auth = AuthorizationService(db).create_mock_authorization(int(payload["account_id"]), payload.get("shop_id"), payload.get("scopes", []), actor.id)
        db.commit()
        return serialize_authorization(auth)

    @app.post("/api/authorizations/{id}/revoke")
    def api_revoke(id: int, db: Session = Depends(get_db)):
        actor = current_operator(db)
        auth = AuthorizationService(db).revoke(id, actor.id)
        db.commit()
        return serialize_authorization(auth)

    @app.get("/api/products")
    def api_products(db: Session = Depends(get_db)):
        return db.scalars(select(Product)).all()

    @app.get("/api/products/{id}")
    def api_product(id: int, db: Session = Depends(get_db)):
        return db.get(Product, id)

    @app.get("/api/content-assets")
    def api_assets(db: Session = Depends(get_db)):
        return db.scalars(select(ContentAsset)).all()

    @app.get("/api/content-assets/{id}")
    def api_asset(id: int, db: Session = Depends(get_db)):
        return db.get(ContentAsset, id)

    @app.post("/api/content-assets/{id}/submit-review")
    def api_submit_review(id: int, db: Session = Depends(get_db)):
        actor = current_operator(db)
        asset = ContentAssetService(db).submit_review(id, actor.id)
        db.commit()
        return serialize(asset)

    @app.post("/api/content-assets/{id}/approve")
    def api_approve(id: int, payload: dict, db: Session = Depends(get_db)):
        actor = current_operator(db)
        asset = ReviewService(db).approve(id, payload.get("checklist", {}), actor.id)
        db.commit()
        return serialize(asset)

    @app.post("/api/content-assets/{id}/reject")
    def api_reject(id: int, payload: dict, db: Session = Depends(get_db)):
        actor = current_operator(db)
        asset = ReviewService(db).reject(id, payload.get("reason", ""), actor.id)
        db.commit()
        return serialize(asset)

    @app.post("/api/publish-tasks")
    def api_create_publish_task(payload: dict, db: Session = Depends(get_db)):
        actor = current_operator(db)
        task = PublishService(db).create_task(payload, actor.id)
        db.commit()
        return serialize(task)

    @app.get("/api/publish-tasks")
    def api_publish_tasks(db: Session = Depends(get_db)):
        return db.scalars(select(PublishTask)).all()

    @app.get("/api/publish-tasks/{id}")
    def api_publish_task(id: int, db: Session = Depends(get_db)):
        return db.get(PublishTask, id)

    @app.post("/api/publish-tasks/{id}/retry")
    def api_retry(id: int, db: Session = Depends(get_db)):
        actor = current_operator(db)
        task = PublishService(db).retry(id, actor.id)
        db.commit()
        return serialize(task)

    @app.post("/api/publish-tasks/{id}/cancel")
    def api_cancel(id: int, db: Session = Depends(get_db)):
        actor = current_operator(db)
        task = PublishService(db).cancel(id, actor.id)
        db.commit()
        return serialize(task)

    @app.post("/api/platform-videos/{id}/sync-performance")
    def api_sync_perf(id: int, db: Session = Depends(get_db)):
        actor = current_operator(db)
        snapshot = PerformanceService(db).sync(id, actor.id)
        db.commit()
        return serialize(snapshot)

    @app.get("/api/platform-videos/{id}/performance")
    def api_perf(id: int, db: Session = Depends(get_db)):
        return db.scalars(select(PerformanceSnapshot).where(PerformanceSnapshot.platform_video_id == id)).all()

    @app.get("/api/sync-runs")
    def api_sync_runs(db: Session = Depends(get_db)):
        return db.scalars(select(SyncRun)).all()

    @app.get("/api/audit-logs")
    def api_audit_logs(db: Session = Depends(get_db)):
        return db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc())).all()

    @app.post("/api/accounts/{id}/delete-performance-data")
    def api_delete_perf(id: int, payload: dict, db: Session = Depends(get_db)):
        actor = current_operator(db)
        deleted = DataDeletionService(db).delete_performance_for_account(id, actor.id, bool(payload.get("confirmed")))
        db.commit()
        return {"deleted_snapshots": deleted}

    if settings.dev_controls_enabled:
        @app.post("/dev/mock/publish-tasks/{task_id}/advance")
        def dev_advance(task_id: int, to_status: str | None = Form(None), db: Session = Depends(get_db)):
            actor = current_operator(db)
            task = db.get(PublishTask, task_id)
            if not task:
                raise AppError("PUBLISH_TASK_NOT_FOUND", "Publish task was not found.", 404)
            next_status = to_status
            if not next_status:
                order = {"QUEUED": "UPLOADING", "UPLOADING": "PROCESSING", "PROCESSING": "PUBLISHED"}
                next_status = order.get(task.status)
            if not next_status:
                raise AppError("NO_VALID_ADVANCE", "No valid next status for this task.", 422)
            task = PublishService(db).transition(task_id, next_status, actor.id, "Development Mock advance")
            db.commit()
            return serialize(task)

        @app.post("/dev/mock/publish-tasks/{task_id}/fail")
        def dev_fail(task_id: int, db: Session = Depends(get_db)):
            actor = current_operator(db)
            task = PublishService(db).transition(task_id, "FAILED", actor.id, "Development Mock failure")
            db.commit()
            return serialize(task)

        @app.post("/dev/mock/videos/{video_id}/generate-performance")
        def dev_perf(video_id: int, db: Session = Depends(get_db)):
            actor = current_operator(db)
            snapshot = PerformanceService(db).sync(video_id, actor.id)
            db.commit()
            return serialize(snapshot)

        @app.post("/dev/mock/products/sync")
        def dev_products_sync(db: Session = Depends(get_db)):
            run = SyncRun(sync_type="PRODUCTS", resource_type="TikTokShop", resource_id="all", status="SUCCESS", processed_count=3, success_count=3, finished_at=datetime.utcnow(), source="MOCK_TIKTOK_API")
            db.add(run)
            db.commit()
            return serialize(run)

    return app


app = create_app()
