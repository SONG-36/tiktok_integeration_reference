# User Flow

1. Operator opens the dashboard and sees `Mock TikTok Environment`.
2. Operator creates a Mock image or video through `/generate-image` or `/generate-video`.
3. The generation result becomes a `ContentAsset` with `source=MOCK_SEED`.
4. Operator submits the asset for review.
5. Reviewer opens the review page, checks all manual checklist items, and approves or rejects.
6. Approved video assets become available under publish configuration.
7. Operator opens Mock authorization, selects a test account, shop, and internal scopes.
8. System creates an `ACTIVE` `Authorization` and masks Mock token display.
9. Operator prepares products from the seeded product center.
10. Operator selects account, shop, product, caption, hashtags, visibility, declarations, and final manual confirmation.
11. Backend validates the asset, authorization, scopes, product, caption, hashtags, and idempotency key.
12. System creates a `PublishTask` in `QUEUED`.
13. Development Mock controls advance `QUEUED -> UPLOADING -> PROCESSING -> PUBLISHED` or fail/cancel where allowed.
14. When published, system creates Mock `platform_publish_id`, Mock `platform_video_id`, `published_at`, and `PlatformVideo`.
15. Operator syncs performance data. Each sync creates a new `PerformanceSnapshot` and `SyncRun`.
16. UI labels raw platform metrics as `MOCK_TIKTOK_API` and engagement rate as `SYSTEM_CALCULATED`.
17. Operator can revoke authorization. Revoked authorizations cannot publish.
18. Operator can delete synced performance snapshots for an account after second confirmation. Audit logs and assets remain.
