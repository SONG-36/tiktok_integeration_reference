# Demo Script

Duration: 5 to 8 minutes.

1. Open `/dashboard` and point out `Mock TikTok Environment`.
2. Open `/generate-image`, submit a prompt, and show the resulting `MOCK_SEED` content asset.
3. Open `/generate-video`, submit a prompt, and show it in `/assets`.
4. Open `/mock-tiktok/authorize`, show `Mock TikTok Authorization`, choose account, shop, and internal scopes, then confirm.
5. Open account detail and show authorization status, scopes, expiry, and masked Mock token.
6. Open an asset, submit it to review, open review page, check all manual checklist items, and approve.
7. Open `/publish`, choose the approved video, select account, shop, product, authorization, caption, hashtags, declarations, and final manual confirmation.
8. Create `PublishTask` and show initial `QUEUED` state.
9. Use development Mock controls to advance `QUEUED -> UPLOADING -> PROCESSING`.
10. Advance to `PUBLISHED` and show Mock `platform_publish_id`, Mock `platform_video_id`, and `published_at`.
11. Open performance page, sync performance, and show historical snapshots.
12. Point out metric sources: `MOCK_TIKTOK_API`, `SYSTEM_CALCULATED`, and commerce metrics unavailable.
13. Open data and authorization page, revoke authorization, and explain revoked authorizations cannot publish.
14. Delete synchronized performance data with second confirmation.
15. Close by restating that this is an interface reference prototype, not a real TikTok integration.
