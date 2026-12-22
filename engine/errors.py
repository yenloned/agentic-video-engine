"""Typed errors used across the production engine."""

from __future__ import annotations


class PipelineError(Exception):
    """Base error for expected pipeline failures."""

    exit_code = 1


class ValidationError(PipelineError):
    """Configuration, storyboard, or manifest validation failed."""


class CustomizationError(PipelineError):
    """Required creative customization is missing before a production run."""

    exit_code = 2


class PrivacyError(PipelineError):
    """A private path or credential-safety rule was violated."""


class ApprovalError(PipelineError):
    """A required human approval gate is not satisfied."""


class BudgetError(PipelineError):
    """Cost estimate is missing, unreliable, or exceeds the episode budget."""


class ModelBudgetError(PipelineError):
    """A third-party Cursor model call is paused by the usage gate."""

    exit_code = 2


class StateError(PipelineError):
    """An episode state transition is not allowed."""


class ProviderError(PipelineError):
    """A generation provider operation failed or is unavailable."""


class UnsupportedOperationError(ProviderError):
    """The provider does not support the requested operation."""


class AuthRequiredError(ProviderError):
    """Provider authentication is required before the operation can run."""


class RecoveryError(PipelineError):
    """Interrupted job recovery cannot continue safely."""


class AssemblyError(PipelineError):
    """FFmpeg assembly or media validation failed."""
