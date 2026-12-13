"""Safe exceptions exposed by the research service."""


class ResearchError(RuntimeError):
    """Research could not be completed with the available evidence."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.public_message = message


class ResearchCancelled(ResearchError):
    """The caller requested cancellation between bounded provider operations."""


class ProviderError(ResearchError):
    """A provider failed; messages must never include raw responses or keys."""
