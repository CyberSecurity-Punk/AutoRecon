"""Exception types shared by AutoRecon components."""


class AutoReconError(Exception):
    """Base class for application errors."""


class ConfigurationError(AutoReconError):
    """Configuration could not be loaded or validated."""


class TargetValidationError(AutoReconError):
    """A target value is invalid."""


class AuthorizationError(AutoReconError):
    """Required authorization is absent or invalid."""


class ScopeViolationError(AuthorizationError):
    """An asset falls outside the approved scope."""


class ExternalToolError(AutoReconError):
    """An external tool could not be used."""


class ScanTimeoutError(AutoReconError):
    """An assessment task exceeded its time allowance."""


class StorageError(AutoReconError):
    """Local directories, logs, or data could not be accessed."""


class ReportGenerationError(AutoReconError):
    """A report could not be generated."""
