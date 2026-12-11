"""Read bounded, caller-supplied evidence from local files."""

from codecs import BOM_UTF8
from collections.abc import Iterator
from contextlib import contextmanager
from os import fstat
from pathlib import Path
from stat import S_ISREG
from typing import BinaryIO

from autorecon.core.exceptions import ConfigurationError, StorageError
from autorecon.utils.file_manager import resolve_local_path

MAX_INPUT_BYTES = 1024 * 1024
DEFAULT_EVIDENCE_RECORD_BYTES = 64 * 1024


def require_local_file(path: Path) -> Path:
    """Resolve an existing regular file without opening it."""
    try:
        resolved = resolve_local_path(path)
        if S_ISREG(resolved.stat().st_mode):
            return resolved
    except (OSError, StorageError):
        pass
    raise ConfigurationError("Select an existing local regular file.") from None


@contextmanager
def open_evidence_lines(
    path: Path,
    *,
    max_records: int,
    max_record_bytes: int = DEFAULT_EVIDENCE_RECORD_BYTES,
) -> Iterator[Iterator[str]]:
    """Stream nonempty UTF-8 records within the file, record, and row limits."""
    if type(max_records) is not int or max_records < 0:
        raise ConfigurationError("The evidence record count limit must be a nonnegative integer.")
    if type(max_record_bytes) is not int or not 1 <= max_record_bytes <= MAX_INPUT_BYTES:
        raise ConfigurationError("The evidence record size limit must be between 1 byte and 1 MiB.")
    path = require_local_file(path)
    try:
        stream = path.open("rb")
    except OSError:
        raise ConfigurationError("Could not read the local UTF-8 evidence file.") from None
    with stream:
        try:
            info = fstat(stream.fileno())
        except OSError:
            raise ConfigurationError("Could not read the local UTF-8 evidence file.") from None
        if not S_ISREG(info.st_mode):
            raise ConfigurationError("Select an existing local regular file.")
        if info.st_size > MAX_INPUT_BYTES:
            raise ConfigurationError("Evidence input exceeds 1 MiB.")
        yield _iter_evidence_lines(stream, max_records, max_record_bytes)


def _iter_evidence_lines(
    stream: BinaryIO, max_records: int, max_record_bytes: int
) -> Iterator[str]:
    total_bytes = count = 0
    try:
        while True:
            first_line = total_bytes == 0
            # Allow CRLF, a leading UTF-8 BOM, and one byte to detect overflow.
            overhead = 3 + (len(BOM_UTF8) if first_line else 0)
            raw = stream.readline(
                min(max_record_bytes + overhead, MAX_INPUT_BYTES - total_bytes + 1)
            )
            if not raw:
                return
            total_bytes += len(raw)
            if total_bytes > MAX_INPUT_BYTES:
                raise ConfigurationError("Evidence input exceeds 1 MiB.")
            if first_line:
                raw = raw.removeprefix(BOM_UTF8)
            raw = raw.removesuffix(b"\n").removesuffix(b"\r")
            if len(raw) > max_record_bytes:
                raise ConfigurationError(f"Evidence record exceeds {max_record_bytes} bytes.")
            if not raw:
                continue
            count += 1
            if count > max_records:
                raise ConfigurationError(f"Evidence input exceeds {max_records} records.")
            yield raw.decode("utf-8")
    except (OSError, UnicodeError):
        raise ConfigurationError("Could not read the local UTF-8 evidence file.") from None


def read_evidence_lines(path: Path, *, max_records: int) -> tuple[str, ...]:
    """Return local evidence records as a tuple for existing callers."""
    with open_evidence_lines(
        path, max_records=max_records, max_record_bytes=MAX_INPUT_BYTES
    ) as records:
        return tuple(records)
