"""JSON logging.

The spec suggested structlog, but every logger call in this codebase
already uses the stdlib `logging` API consistently — `logging.getLogger(...)`
plus `extra={...}` dicts, dozens of call sites across every module (auth,
middleware, agents, ingestion, evals...). structlog's own API
(`log.info("event", key=value)`) is a different calling convention, not a
drop-in — adopting it for real would mean rewriting every one of those call
sites for no behavioral gain. python-json-logger instead formats the
*existing* stdlib LogRecords (including their `extra` fields) as JSON, so
every call site gets structured JSON output completely unchanged.
"""

import logging
import logging.config


def configure_logging(level: str = "INFO") -> None:
    """Call once at process startup, before anything else logs (see
    app/main.py) — reconfiguring handlers after loggers are already in use
    just means some early lines aren't JSON."""
    logging.config.dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "json": {
                    "()": "pythonjsonlogger.json.JsonFormatter",
                    "format": "%(asctime)s %(name)s %(levelname)s %(message)s",
                }
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "formatter": "json",
                }
            },
            "root": {"handlers": ["console"], "level": level},
            "loggers": {
                # Quiet the noisiest third-party loggers down to warnings —
                # everything under "vakeel.*" (this app's own loggers, see
                # every module's `logging.getLogger("vakeel...")`) stays at
                # `level` via propagation to root.
                "uvicorn.access": {"level": "WARNING"},
                "httpx": {"level": "WARNING"},
            },
        }
    )
