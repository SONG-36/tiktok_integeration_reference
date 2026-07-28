# TikTok API Mapping

| Local Feature | Current Mock Method | Future Real Capability | Official Interface | Scope | Direction | Failure Handling | Implemented |
|---|---|---|---|---|---|---|---|
| Mock authorization start | `MockTikTokAdapter.complete_authorization` | OAuth authorization | 待确认 | 待确认 | Platform -> Local | create ERROR/PENDING flow | Mock only |
| Revoke authorization | `revoke_authorization` | Token revoke or disconnect | 待确认 | 待确认 | Local -> Platform | keep audit, block publish | Mock only |
| Validate authorization | `validate_authorization` | Token validation | 待确认 | 待确认 | Local -> Platform | mark expired/error | Mock only |
| Create publish | `create_publish` | Content posting upload/create | 待确认 | 待确认 | Local -> Platform | FAILED event | Mock only |
| Publish status | `get_publish_status` / state machine | Platform status polling | 待确认 | 待确认 | Platform -> Local | keep PROCESSING until final | Mock only |
| Product sync | `sync_products` | Shop product listing | 待确认 | 待确认 | Platform -> Local | partial success SyncRun | Mock only |
| Performance sync | `sync_performance` | Video metrics read | 待确认 | 待确认 | Platform -> Local | unavailable metrics are not zero | Mock only |
| Engagement rate | local formula | May remain local BI metric | Not platform API | None | Local calculation | `None` when views=0 | Yes |

No unverified endpoint URL, official scope, field name, or platform capability is hardcoded as real support. `RealTikTokAdapter` raises `NotImplementedError` with an explicit verification warning.
