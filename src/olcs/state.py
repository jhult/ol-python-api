"""Shared application state for the OpenLibrary client."""

from olcs.open_library import OpenLibraryClient

_ol_client: OpenLibraryClient | None = None


def get_ol_client() -> OpenLibraryClient:
    """Get the shared OpenLibrary client instance."""
    if _ol_client is None:
        raise RuntimeError("OpenLibrary client not initialized. App may not have started.")
    return _ol_client


def set_ol_client(client: OpenLibraryClient | None) -> None:
    """Set the shared OpenLibrary client instance."""
    global _ol_client
    _ol_client = client