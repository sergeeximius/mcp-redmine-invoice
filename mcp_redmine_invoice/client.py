"""Lazy Redmine client singleton."""

from __future__ import annotations

import logging
from threading import Lock
from typing import Optional

from redminelib import Redmine

from mcp_redmine_invoice.config import RedmineSettings, load_settings

logger = logging.getLogger(__name__)

_client: Optional[Redmine] = None
_settings: Optional[RedmineSettings] = None
_lock = Lock()


def get_settings() -> RedmineSettings:
    """Return cached settings, loading them on first access."""
    global _settings
    if _settings is None:
        with _lock:
            if _settings is None:
                _settings = load_settings()
    return _settings


def get_client() -> Redmine:
    """Return a cached :class:`redminelib.Redmine` instance.

    The client is created on first use and reused for the lifetime of the
    process. Raises :class:`mcp_redmine_invoice.config.ConfigError` if the
    environment is not configured.
    """
    global _client
    if _client is None:
        with _lock:
            if _client is None:
                settings = get_settings()
                _client = Redmine(
                    settings.url,
                    key=settings.api_key,
                    requests={"verify": settings.verify_ssl},
                )
                logger.info("Initialised Redmine client at %s", settings.url)
    return _client


def reset_for_tests() -> None:
    """Drop cached client and settings. Intended for tests only."""
    global _client, _settings
    with _lock:
        _client = None
        _settings = None
