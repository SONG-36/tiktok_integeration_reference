from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.models import AuditLog


class AuditService:
    def __init__(self, db: Session):
        self.db = db

    def log(
        self,
        action: str,
        resource_type: str,
        resource_id: str | int,
        result: str = "SUCCESS",
        summary: str = "",
        actor_id: int | None = None,
        request_id: str | None = None,
    ) -> AuditLog:
        safe_summary = summary.replace("mock_access_", "mock_access_****").replace("mock_refresh_", "mock_refresh_****")
        entry = AuditLog(
            actor_id=actor_id,
            action=action,
            resource_type=resource_type,
            resource_id=str(resource_id),
            result=result,
            summary=safe_summary,
            request_id=request_id or str(uuid.uuid4()),
        )
        self.db.add(entry)
        return entry
