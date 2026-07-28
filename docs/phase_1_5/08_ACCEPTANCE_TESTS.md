# Acceptance Tests

1. Given the app is seeded, when the operator opens `/dashboard`, then Mock notice and operational counts are visible.
2. Given no real generator exists in the empty starting repo, when the operator posts to `/generate-video`, then a `MOCK_SEED` video `ContentAsset` is created.
3. Given seeded accounts, when the operator opens `/mock-tiktok/authorize`, then the page says `Mock TikTok Authorization`.
4. Given selected internal scopes, when Mock authorization is submitted, then an `ACTIVE` authorization is created with stored scopes.
5. Given an active authorization, when revoked, then status becomes `REVOKED` and publishing with it is rejected.
6. Given a generated asset, when submitted for review, then status becomes `PENDING_REVIEW`.
7. Given all checklist items are checked, when reviewer approves, then status becomes `APPROVED`.
8. Given rejection reason is provided, when reviewer rejects, then status becomes `REJECTED`.
9. Given an unapproved or rejected asset, when publishing is attempted, then backend rejects it.
10. Given an approved video, active authorization, active attachable product, caption, hashtags, and manual confirmation, when creating a task, then `PublishTask` is `QUEUED`.
11. Given the same idempotency key is submitted twice, then only one task exists.
12. Given a queued task, when dev Mock advances it step by step, then it reaches `PUBLISHED` only through `UPLOADING` and `PROCESSING`.
13. Given a queued task, when trying `QUEUED -> PUBLISHED`, then response is `409`.
14. Given a failed task, when retrying, then status becomes `QUEUED`.
15. Given a published task, when performance sync runs, then a new historical snapshot is inserted.
16. Given `views=0`, when engagement rate is calculated, then result is `None`.
17. Given unavailable commerce metrics, when viewing performance, then UI says unavailable instead of `0`.
18. Given account performance data exists, when deletion is confirmed, then snapshots and performance sync runs are removed while audit logs remain.
19. Given `APP_ENV=production`, when calling `/dev/mock/*`, then response is `404`.
20. Given audit logs are displayed, then full Mock tokens are not present.
