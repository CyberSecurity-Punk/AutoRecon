"""Read bounded hostname evidence from local files."""

from pathlib import Path

from autorecon.models.hostnames import MAX_HOSTNAME_ROWS
from autorecon.utils.evidence_file import read_evidence_lines


def read_hostname_file(path: Path) -> tuple[str, ...]:
    """Read one hostname per UTF-8 line without collecting external evidence."""
    return read_evidence_lines(path, max_records=MAX_HOSTNAME_ROWS)
