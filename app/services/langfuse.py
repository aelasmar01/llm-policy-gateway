from __future__ import annotations

import logging
from typing import Any

from app.core.settings import Settings

logger = logging.getLogger(__name__)


class LangfuseService:
    def __init__(self, settings: Settings) -> None:
        self.enabled = settings.langfuse_enabled
        self.client: Any = None
        if not self.enabled:
            return

        has_langfuse_creds = all(
            [
                settings.langfuse_host,
                settings.langfuse_public_key,
                settings.langfuse_secret_key,
            ]
        )
        if not has_langfuse_creds:
            logger.warning("langfuse_enabled_but_missing_credentials")
            self.enabled = False
            return

        try:
            from langfuse import Langfuse

            self.client = Langfuse(
                host=settings.langfuse_host,
                public_key=settings.langfuse_public_key,
                secret_key=settings.langfuse_secret_key,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("langfuse_init_failed", extra={"error": str(exc)})
            self.enabled = False

    def log_event(self, *, trace_id: str, name: str, metadata: dict[str, Any]) -> None:
        if not self.enabled or self.client is None:
            return
        try:
            self.client.trace(id=trace_id, name=name, metadata=metadata)
        except Exception as exc:  # noqa: BLE001
            logger.warning("langfuse_log_failed", extra={"error": str(exc)})
