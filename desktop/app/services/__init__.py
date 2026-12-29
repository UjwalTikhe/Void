"""Optional desktop services.

Only local, dependency-free services are imported eagerly. Network-backed
profile helpers remain available as an explicit optional module so importing
the desktop shell never performs a request or requires an extra package.
"""

from app.services.api_client import APIClient
from app.services.settings_store import AppSettings, SettingsError, SettingsStore
from app.services.workspace_store import DatasetProfileError, WorkspaceError, WorkspaceStore

__all__ = [
    "APIClient",
    "AppSettings",
    "DatasetProfileError",
    "SettingsError",
    "SettingsStore",
    "WorkspaceError",
    "WorkspaceStore",
    "GmailProfileFetcher",
    "FallbackProfileGenerator",
]


def __getattr__(name: str):
    if name in {"GmailProfileFetcher", "FallbackProfileGenerator"}:
        from app.services.gmail_profile import FallbackProfileGenerator, GmailProfileFetcher

        return {
            "GmailProfileFetcher": GmailProfileFetcher,
            "FallbackProfileGenerator": FallbackProfileGenerator,
        }[name]
    raise AttributeError(name)
