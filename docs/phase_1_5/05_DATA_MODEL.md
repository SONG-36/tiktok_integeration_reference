# Data Model

## Operator

Local test operator. Fields: `id`, `display_name`, `email`, `status`, timestamps. Unique: `email`.

## TikTokAccount

Mock platform account. Fields: `display_name`, `username`, `market`, `status`, `source`, timestamps. Unique: `username`.

## TikTokShop

Mock shop. Fields: `name`, `market`, `platform_shop_id`, `status`, `source`, timestamps. Unique: `platform_shop_id`.

## Authorization

Mock authorization. Fields include `account_id`, `shop_id`, `provider`, `status`, `scopes_json`, `access_token_mock`, `refresh_token_mock`, `expires_at`, `revoked_at`, `last_verified_at`.
Sensitive: full Mock token is stored for prototype traceability but only masked in UI and never logged in full.
Delete strategy: retained when performance data is deleted.

## Product

Shop product. Fields: `shop_id`, `name`, `sku`, `platform_product_id`, `market`, `status`, `allow_attachment`, `source`, `last_synced_at`.
Unique: `(shop_id, sku)`.

## GenerationTask

Generation metadata. Fields: `task_type`, `status`, `prompt`, `model`, `output_asset_id`, timestamps.

## ContentAsset

Generated or seeded content. Fields: `asset_type`, `filename`, `file_path`, `mime_type`, `size_bytes`, duration, dimensions, `source`, `generation_task_id`, `product_id`, `review_status`, timestamps.
Delete strategy: not deleted by synchronized-data deletion.

## ReviewRecord

Manual review decision. Fields: `content_asset_id`, `reviewer_id`, `decision`, `checklist_json`, `rejection_reason`, `created_at`.

## PublishTask

Publish configuration and state. Fields include asset/account/shop/product/authorization IDs, `idempotency_key`, caption, hashtags JSON, visibility, declarations, schedule, status, platform IDs, error fields, retry count, submitter, timestamps.
Unique: `idempotency_key`.

## PublishStatusEvent

Status timeline. Fields: `publish_task_id`, `from_status`, `to_status`, `reason`, `source`, `created_at`.

## PlatformVideo

Published platform result. Fields: `publish_task_id`, `account_id`, `platform_video_id`, `published_at`, `source`, `created_at`.
Unique: `platform_video_id`.

## PerformanceSnapshot

Historical metrics. Fields: `platform_video_id`, `views`, `likes`, `comments`, `shares`, `engagement_rate`, `captured_at`, `source`, `created_at`.
Engagement rate is `SYSTEM_CALCULATED`: `(likes + comments + shares) / views`; `views=0` returns `None`.

## SyncRun

Sync execution record. Fields: `sync_type`, `resource_type`, `resource_id`, `status`, counts, error summary, timestamps, source.

## AuditLog

Operation log. Fields: `actor_id`, `action`, `resource_type`, `resource_id`, `result`, `summary`, `request_id`, `created_at`.
Delete strategy: not deleted by normal data deletion.
