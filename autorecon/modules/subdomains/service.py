"""Read bounded hostname evidence from local files."""

from pathlib import Path
from stat import S_ISREG

from autorecon.core.exceptions import ConfigurationError, StorageError
from autorecon.models.hostnames import MAX_HOSTNAME_ROWS
from autorecon.utils.file_manager import resolve_local_path

MAX_INPUT_BYTES = 1024 * 1024


def require_local_file(path: Path) -> Path:
    """Resolve an existing regular file without opening it."""
    try:
        resolved = resolve_local_path(path)
        if S_ISREG(resolved.stat().st_mode):
            return resolved
    except (OSError, StorageError):
        pass
    raise ConfigurationError("Select an existing local regular file.") from None


def read_hostname_file(path: Path) -> tuple[str, ...]:
    """Read one hostname per UTF-8 line without collecting external evidence."""
    path = require_local_file(path)
    try:
        with path.open("rb") as stream:
            data = stream.read(MAX_INPUT_BYTES + 1)
        if len(data) > MAX_INPUT_BYTES:
            raise ConfigurationError("Hostname input exceeds 1 MiB.")
        lines = data.decode("utf-8-sig").split("\n")
    except (OSError, UnicodeError):
        raise ConfigurationError("Could not read the local UTF-8 hostname file.") from None
    records = tuple(line for text in lines if (line := text.removesuffix("\r")))
    if len(records) > MAX_HOSTNAME_ROWS:
        raise ConfigurationError(f"Hostname input exceeds {MAX_HOSTNAME_ROWS} records.")
    return records
