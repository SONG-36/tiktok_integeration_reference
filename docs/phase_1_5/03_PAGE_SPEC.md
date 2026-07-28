# Page Spec

All pages show `Mock TikTok Environment` and `当前为接口接入参考样机，未连接真实 TikTok API`.

## Dashboard

Purpose: operations status summary.
User: internal operator.
Entry: `/dashboard`.
Fields: pending review, approved assets, queued tasks, processing tasks, failed tasks, active authorizations, recent tasks, recent syncs.
Sources: database aggregate queries.
Buttons: navigation only.
States: empty tables show no data; errors use unified error page.
Interfaces: `GET /dashboard`.

## Generate Image / Video

Purpose: preserve content generation entry points.
Entry: `/generate-image`, `/generate-video`.
Fields: prompt.
Backend validation: creates `GenerationTask` and `ContentAsset`.
Source: `MOCK_SEED` when no existing generator exists.
Interfaces: `GET/POST /generate-image`, `GET/POST /generate-video`.

## Accounts And Shops

Purpose: show Mock account authorization status.
Entry: `/accounts`, `/accounts/{id}`.
Fields: display name, username, shop, market, status, scopes, expiry, verification time, source.
Buttons: connect, detail, revoke.
Backend validation: revoke only from `ACTIVE`.
Interfaces: `GET /accounts`, `GET /accounts/{id}`, `POST /authorizations/{id}/revoke`.

## Mock Authorization

Purpose: create internal Mock authorization.
Entry: `/mock-tiktok/authorize`.
Fields: test account, shop, internal scopes.
Buttons: confirm, cancel.
Backend validation: account and shop must exist; scopes are filtered to internal names.
Interfaces: `GET/POST /mock-tiktok/authorize`.

## Product Center

Purpose: inspect products available for attachment.
Entry: `/products`.
Fields: local ID, platform product ID, name, SKU, shop, market, status, allow attachment, source, sync time.
Buttons: create test product.
Backend validation: publish requires `ACTIVE` and `allow_attachment=true`.
Interfaces: `GET /products`, `POST /products`, `GET /products/{id}`.

## Content Assets

Purpose: list and inspect generated or seeded assets.
Entry: `/assets`, `/assets/{id}`.
Fields: type, file, source, product, review status, file availability.
Buttons: submit review, review, configure publish.
Backend validation: submit only from `DRAFT`, `GENERATED`, or `REJECTED`.
Interfaces: asset HTML and API routes.

## Review

Purpose: manual content review.
Entry: `/assets/{id}/review`.
Fields: checklist and rejection reason.
Backend validation: approve requires all checks; reject requires reason.
Interfaces: `POST /assets/{id}/approve`, `POST /assets/{id}/reject`.

## Publish Configuration

Purpose: create a publish task.
Entry: `/publish/{asset_id}`.
Fields: asset, account, shop, product, authorization, caption, hashtags, visibility, comments, commercial declaration, AI declaration, manual confirmation.
Backend validation: service-layer publish validation.
Interfaces: `POST /publish-tasks`, `POST /api/publish-tasks`.

## Publish Tasks

Purpose: inspect processing and results.
Entry: `/publish-tasks`, `/publish-tasks/{id}`.
Fields: task, status, account, product, platform IDs, errors, retries, events.
Buttons: retry, cancel, dev advance, dev fail.
Backend validation: state machine only.
Interfaces: publish task routes and `/dev/mock/*`.

## Performance

Purpose: show published video snapshots.
Entry: `/videos/{id}/performance`.
Fields: views, likes, comments, shares, engagement rate, captured time, source.
Unavailable metrics: product clicks, carts, orders, GMV show `当前权限或接口未接入`.
Interfaces: `POST /videos/{id}/sync-performance`.

## Sync Runs

Purpose: show sync history.
Entry: `/sync-runs`.
Fields: type, status, timing, counts, errors, source.
Interfaces: `GET /sync-runs`, `GET /api/sync-runs`.

## Audit Logs

Purpose: show immutable operation history for the prototype.
Entry: `/audit-logs`.
Fields: time, actor, action, resource, result, summary, request ID.
Sensitive data: full token is never logged.
Interfaces: `GET /audit-logs`.

## Data And Authorization

Purpose: revoke authorization and delete synced performance data.
Entry: `/data-and-authorization`.
Fields: authorizations and account deletion controls.
Backend validation: second confirmation required for deletion.
Interfaces: `POST /data-and-authorization/{account_id}/delete-performance-data`.
