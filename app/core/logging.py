import logging
import sys
from contextvars import ContextVar
from logging.config import dictConfig

from pythonjsonlogger import jsonlogger

REQUEST_ID_CTX: ContextVar[str] = ContextVar("request_id", default="")
TENANT_ID_CTX: ContextVar[str] = ContextVar("tenant_id", default="")


class RequestContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = REQUEST_ID_CTX.get() or ""
        record.tenant_id = TENANT_ID_CTX.get() or ""
        return True


def configure_logging() -> None:
    dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "filters": {
                "request_context": {"()": RequestContextFilter},
            },
            "formatters": {
                "json": {
                    "()": jsonlogger.JsonFormatter,  # type: ignore[attr-defined]
                    "fmt": (
                        "%(asctime)s %(levelname)s %(name)s %(message)s "
                        "%(request_id)s %(tenant_id)s"
                    ),
                }
            },
            "handlers": {
                "default": {
                    "class": "logging.StreamHandler",
                    "stream": sys.stdout,
                    "formatter": "json",
                    "filters": ["request_context"],
                }
            },
            "root": {"level": "INFO", "handlers": ["default"]},
        }
    )
