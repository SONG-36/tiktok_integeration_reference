# API Contract

Errors use:

```json
{
  "error": {
    "code": "AUTHORIZATION_EXPIRED",
    "message": "TikTok authorization has expired.",
    "details": {},
    "request_id": "..."
  }
}
```

## HTML Routes

- `GET /`, `GET /dashboard`
- `GET/POST /generate-image`
- `GET/POST /generate-video`
- `GET /accounts`
- `GET /accounts/{account_id}`
- `GET/POST /mock-tiktok/authorize`
- `POST /authorizations/{authorization_id}/revoke`
- `GET /shops`
- `GET /products`
- `GET /products/{product_id}`
- `GET /assets`
- `GET /assets/{asset_id}`
- `POST /assets/{asset_id}/submit-review`
- `GET /assets/{asset_id}/review`
- `POST /assets/{asset_id}/approve`
- `POST /assets/{asset_id}/reject`
- `GET /publish`
- `GET /publish/{asset_id}`
- `POST /publish-tasks`
- `GET /publish-tasks`
- `GET /publish-tasks/{task_id}`
- `POST /publish-tasks/{task_id}/retry`
- `POST /publish-tasks/{task_id}/cancel`
- `GET /videos/{video_id}/performance`
- `POST /videos/{video_id}/sync-performance`
- `GET /sync-runs`
- `GET /audit-logs`
- `GET /data-and-authorization`
- `POST /data-and-authorization/{account_id}/delete-performance-data`

## JSON Routes

- `GET /api/accounts`
- `GET /api/authorizations`
- `POST /api/authorizations/mock/start`
- `POST /api/authorizations/{id}/revoke`
- `GET /api/products`
- `GET /api/products/{id}`
- `GET /api/content-assets`
- `GET /api/content-assets/{id}`
- `POST /api/content-assets/{id}/submit-review`
- `POST /api/content-assets/{id}/approve`
- `POST /api/content-assets/{id}/reject`
- `POST /api/publish-tasks`
- `GET /api/publish-tasks`
- `GET /api/publish-tasks/{id}`
- `POST /api/publish-tasks/{id}/retry`
- `POST /api/publish-tasks/{id}/cancel`
- `POST /api/platform-videos/{id}/sync-performance`
- `GET /api/platform-videos/{id}/performance`
- `GET /api/sync-runs`
- `GET /api/audit-logs`
- `POST /api/accounts/{id}/delete-performance-data`

## Publish Request

Required fields: `idempotency_key`, `content_asset_id`, `account_id`, `shop_id`, `product_id`, `authorization_id`, `caption`, `hashtags`, `visibility`, `manual_final_confirmed`.

Idempotency: repeated `idempotency_key` returns the existing task and does not create another task.

## Dev Mock Routes

- `POST /dev/mock/publish-tasks/{task_id}/advance`
- `POST /dev/mock/publish-tasks/{task_id}/fail`
- `POST /dev/mock/videos/{video_id}/generate-performance`
- `POST /dev/mock/products/sync`

Registered only when `APP_ENV=development` and `ENABLE_DEV_CONTROLS=true`; otherwise return `404`.
