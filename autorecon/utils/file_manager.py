"""Create and validate local assessment directories."""

from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryFile, mkdtemp

from autorecon.core.exceptions import StorageError


def resolve_child(root: Path, relative: Path) -> Path:
    """Resolve a relative path that must stay below its configured root."""
    if relative.anchor or ".." in relative.parts:
        raise StorageError("Expected a relative path within the configured directory.")
    try:
        root = root.expanduser().resolve()
        candidate = (root / relative).resolve()
    except (OSError, RuntimeError, ValueError) as exc:
        raise StorageError("Could not resolve the requested path.") from exc
    if candidate == root or not candidate.is_relative_to(root):
        raise StorageError("The requested path must stay within the configured directory.")
    return candidate


def ensure_writable_directory(path: Path) -> Path:
    """Create a directory if needed and verify that it accepts writes."""
    try:
        directory = path.expanduser().resolve()
        directory.mkdir(parents=True, exist_ok=True)
        with TemporaryFile(dir=directory):
            pass
    except (OSError, RuntimeError, ValueError) as exc:
        raise StorageError("Could not create or write to the requested directory.") from exc
    return directory


def create_scan_directory(results_dir: Path) -> Path:
    """Reserve a unique result directory with a UTC date prefix."""
    root = ensure_writable_directory(results_dir)
    prefix = datetime.now(UTC).strftime("scan_%Y%m%d_")
    try:
        return Path(mkdtemp(dir=root, prefix=prefix))
    except OSError as exc:
        raise StorageError("Could not create a unique result directory.") from exc
