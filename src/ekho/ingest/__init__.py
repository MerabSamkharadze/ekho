"""Fetching episodes: podcast feeds, downloads within limits and content-addressed storage."""


class IngestError(Exception):
    """An episode could not be fetched within the limits the settings set."""
