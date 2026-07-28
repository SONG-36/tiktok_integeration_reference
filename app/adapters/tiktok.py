from __future__ import annotations

from datetime import datetime, timedelta


class TikTokAdapter:
    def start_authorization(self):
        raise NotImplementedError

    def complete_authorization(self, account_id: int, scopes: list[str]):
        raise NotImplementedError

    def revoke_authorization(self, authorization_id: int):
        raise NotImplementedError

    def validate_authorization(self, authorization_id: int):
        raise NotImplementedError

    def create_publish(self, task_id: int):
        raise NotImplementedError

    def get_publish_status(self, task_id: int):
        raise NotImplementedError

    def sync_performance(self, platform_video_id: int, sequence: int = 1):
        raise NotImplementedError

    def sync_products(self, shop_id: int):
        raise NotImplementedError


class RealTikTokAdapter(TikTokAdapter):
    def _not_implemented(self):
        raise NotImplementedError("Official TikTok API mapping must be verified before implementation.")

    start_authorization = _not_implemented
    complete_authorization = _not_implemented
    revoke_authorization = _not_implemented
    validate_authorization = _not_implemented
    create_publish = _not_implemented
    get_publish_status = _not_implemented
    sync_performance = _not_implemented
    sync_products = _not_implemented


class MockTikTokAdapter(TikTokAdapter):
    source = "MOCK_TIKTOK_API"

    def complete_authorization(self, account_id: int, scopes: list[str]):
        scope_key = "-".join(sorted(scopes)) or "none"
        return {
            "access_token_mock": f"mock_access_account_{account_id}_{scope_key}_1234",
            "refresh_token_mock": f"mock_refresh_account_{account_id}_{scope_key}_9876",
            "expires_at": datetime.utcnow() + timedelta(days=30),
            "last_verified_at": datetime.utcnow(),
            "source": self.source,
        }

    def revoke_authorization(self, authorization_id: int):
        return {"revoked_at": datetime.utcnow(), "source": self.source}

    def validate_authorization(self, authorization_id: int):
        return {"valid": True, "validated_at": datetime.utcnow(), "source": self.source}

    def create_publish(self, task_id: int):
        return {
            "platform_publish_id": f"mock_publish_{task_id:06d}",
            "source": self.source,
        }

    def publish_success(self, task_id: int):
        return {
            "platform_publish_id": f"mock_publish_{task_id:06d}",
            "platform_video_id": f"mock_video_{task_id:06d}",
            "published_at": datetime.utcnow(),
            "source": self.source,
        }

    def sync_performance(self, platform_video_id: int, sequence: int = 1):
        views = 1000 + platform_video_id * 10 + sequence * 100
        likes = 80 + sequence * 5
        comments = 12 + sequence
        shares = 7 + sequence
        return {
            "views": views,
            "likes": likes,
            "comments": comments,
            "shares": shares,
            "source": self.source,
            "captured_at": datetime.utcnow(),
        }

    def sync_products(self, shop_id: int):
        return {
            "processed_count": 3,
            "success_count": 3,
            "failure_count": 0,
            "source": self.source,
        }
