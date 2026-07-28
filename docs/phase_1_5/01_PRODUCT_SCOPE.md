# Product Scope

## Product Goal

TikTok Operations Studio is an enterprise-internal reference prototype for content review, Mock account authorization, video publishing workflow, platform processing simulation, performance sync, authorization revocation, and synchronized-data deletion.

## Enterprise Mode

The product assumes a local internal operator, not public SaaS users. Authentication, multi-tenant isolation, billing, payment, and complex RBAC are out of scope.

## Scope

- Keep image and video generation entry points.
- Register generation outputs as `ContentAsset`.
- Review assets manually before publishing.
- Select account, shop, and product before publishing.
- Create idempotent `PublishTask` records.
- Simulate TikTok processing through `MockTikTokAdapter`.
- Store historical `PerformanceSnapshot` rows.
- Revoke authorizations and delete synced performance data.
- Provide HTML pages, JSON API, OpenAPI, tests, and product docs.

## Explicitly Not Done

No real TikTok OAuth, Content Posting API, Shop API, order data, GMV, attribution, ads, automated publishing, batch blasting, Redis, Celery, Kafka, Kubernetes, payment, or production secret management.

## Mock Boundary

Every platform value is labeled as Mock. Internal scopes such as `video.publish` are prototype names only. Future official TikTok mappings must be verified before implementation.

## Success Criteria

The prototype is successful when product, frontend, and backend reviewers can trace pages, state, data, validation, and API contracts from asset creation through deletion without mistaking Mock data for real platform data.

## Non-Functional Limits

The app uses SQLite and synchronous request handling. It is not designed for concurrency, production security, platform SLAs, or real platform rate limits.
