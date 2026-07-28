# State Machines

## Authorization

Legal:

- `PENDING -> ACTIVE`
- `PENDING -> ERROR`
- `ACTIVE -> EXPIRED`
- `ACTIVE -> REVOKED`
- `ACTIVE -> ERROR`
- `EXPIRED -> PENDING`
- `ERROR -> PENDING`

Forbidden:

- `REVOKED -> ACTIVE`

Implemented path: Mock authorization creates `ACTIVE`; revocation requires `ACTIVE` and sets `REVOKED`.

## ContentAsset Review

Legal:

- `DRAFT -> GENERATED`
- `GENERATED -> PENDING_REVIEW`
- `PENDING_REVIEW -> APPROVED`
- `PENDING_REVIEW -> REJECTED`
- `REJECTED -> PENDING_REVIEW`

Publishing requires `APPROVED` and `asset_type=VIDEO`.

## PublishTask

Legal:

- `DRAFT -> QUEUED`
- `QUEUED -> UPLOADING`
- `QUEUED -> CANCELLED`
- `QUEUED -> FAILED`
- `UPLOADING -> PROCESSING`
- `UPLOADING -> FAILED`
- `PROCESSING -> PUBLISHED`
- `PROCESSING -> FAILED`
- `FAILED -> QUEUED`

Forbidden examples:

- `QUEUED -> PUBLISHED`
- `UPLOADING -> PUBLISHED`
- `PUBLISHED -> PROCESSING`
- `PUBLISHED -> FAILED`
- `CANCELLED -> QUEUED`
- `PUBLISHED -> CANCELLED`

Each transition writes `PublishStatusEvent` and `AuditLog`. Illegal transitions return `409` with `ILLEGAL_PUBLISH_STATUS_TRANSITION`.

## SyncRun

Seed and services use:

- `PENDING`
- `RUNNING`
- `SUCCESS`
- `PARTIAL_SUCCESS`
- `FAILED`

Implemented sync writes `SUCCESS` records for Mock product, account, publish status, and performance flows.
