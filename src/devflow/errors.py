"""Exception types shared across DevFlow."""


class DevFlowError(Exception):
    """A user-facing error. The CLI prints the message and exits with ``exit_code``."""

    def __init__(self, message: str, exit_code: int = 1) -> None:
        super().__init__(message)
        self.exit_code = exit_code


class ConfigError(DevFlowError):
    """Raised when ``devflow.toml`` (or ``[tool.devflow]``) is missing or invalid."""


class GitError(DevFlowError):
    """Raised when a git command fails or git is unavailable."""
