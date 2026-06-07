"""Backward-compatible re-exports — prefer labelapp.core.settings."""

from labelapp.core.settings import (
    APP_NAME,
    APP_SLUG,
    DEFAULT_LABEL_H_MM,
    DEFAULT_LABEL_W_MM,
    DEFAULT_LOCALE,
    LABEL_H_MAX_MM,
    LABEL_H_MIN_MM,
    LABEL_W_MAX_MM,
    LABEL_W_MIN_MM,
    SUPPORTED_LOCALES,
    Settings,
    settings,
)

__all__ = [
    "APP_NAME",
    "APP_SLUG",
    "DEFAULT_LABEL_W_MM",
    "DEFAULT_LABEL_H_MM",
    "LABEL_W_MIN_MM",
    "LABEL_W_MAX_MM",
    "LABEL_H_MIN_MM",
    "LABEL_H_MAX_MM",
    "DEFAULT_LOCALE",
    "SUPPORTED_LOCALES",
    "Settings",
    "settings",
]
