"""Scrub access-log URLs and common credentials before forwarding log records."""

import logging
import re


def redact(text: str) -> str:
    text = re.sub(
        r"(?i)(Bearer\s+|(?:api[_-]?key|password|secret)\s*[=:]\s*)[^\s,&]+",
        r"\1[redacted]",
        text,
    )
    text = re.sub(r"\b(?:sk-ant-|re_)[A-Za-z0-9_-]{12,}", "[redacted]", text)
    return re.sub(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b", "[email]", text)


class SafeLog(logging.Filter):
    def filter(self, record):
        if (
            record.name == "uvicorn.access"
            and isinstance(record.args, tuple)
            and len(record.args) == 5
        ):
            address, method, path, protocol, status = record.args
            record.args = (
                "[client]",
                method,
                str(path).partition("?")[0],
                protocol,
                status,
            )
        else:
            record.msg, record.args = redact(record.getMessage()), ()
        return True


def configure():
    for name in ("uvicorn.access", "uvicorn.error", "httpx", "anthropic", "httpcore"):
        logger = logging.getLogger(name)
        if not any(isinstance(f, SafeLog) for f in logger.filters):
            logger.addFilter(SafeLog())
