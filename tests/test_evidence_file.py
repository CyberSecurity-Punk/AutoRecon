from codecs import BOM_UTF8
from pathlib import Path

import pytest

from autorecon.core.exceptions import ConfigurationError
from autorecon.utils import evidence_file


def test_stream_preserves_bom_lf_crlf_and_empty_line_semantics(tmp_path: Path) -> None:
    path = tmp_path / "evidence.jsonl"
    path.write_bytes(BOM_UTF8 + b"alpha\r\n\r\n \n" + BOM_UTF8 + b"beta\rgamma\r")

    with evidence_file.open_evidence_lines(path, max_records=3) as records:
        assert list(records) == ["alpha", " ", "\ufeffbeta\rgamma"]
    assert evidence_file.read_evidence_lines(path, max_records=3) == (
        "alpha",
        " ",
        "\ufeffbeta\rgamma",
    )


def test_record_byte_cap_excludes_bom_and_line_terminators(tmp_path: Path) -> None:
    path = tmp_path / "evidence.jsonl"
    four_bytes = "éé".encode()
    path.write_bytes(BOM_UTF8 + four_bytes + b"\r\n" + four_bytes + b"\r\n" + four_bytes + b"x")

    with evidence_file.open_evidence_lines(path, max_records=3, max_record_bytes=4) as records:
        assert next(records) == "éé"
        assert next(records) == "éé"
        with pytest.raises(ConfigurationError, match="Evidence record exceeds 4 bytes"):
            next(records)


def test_stream_rejects_known_oversized_file_before_yielding_records(tmp_path: Path) -> None:
    path = tmp_path / "large.jsonl"
    with path.open("wb") as stream:
        stream.truncate(evidence_file.MAX_INPUT_BYTES + 1)

    with (
        pytest.raises(ConfigurationError, match="Evidence input exceeds 1 MiB"),
        evidence_file.open_evidence_lines(path, max_records=10),
    ):
        pytest.fail("An oversized file must be rejected before iteration.")


def test_stream_enforces_total_limit_if_file_grows_after_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(evidence_file, "MAX_INPUT_BYTES", 20)
    path = tmp_path / "evidence.jsonl"
    path.write_bytes(b"first\n")

    with evidence_file.open_evidence_lines(path, max_records=3, max_record_bytes=20) as records:
        assert next(records) == "first"
        with path.open("ab") as stream:
            stream.write(b"abcdefghijklmnop\n")
        with pytest.raises(ConfigurationError, match="Evidence input exceeds"):
            next(records)


def test_stream_counts_only_nonempty_records(tmp_path: Path) -> None:
    path = tmp_path / "evidence.jsonl"
    path.write_bytes(b"one\n\n\r\ntwo\nthree\n")

    with evidence_file.open_evidence_lines(path, max_records=2) as records:
        assert next(records) == "one"
        assert next(records) == "two"
        with pytest.raises(ConfigurationError, match="Evidence input exceeds 2 records"):
            next(records)


def test_stream_decodes_lazily_and_redacts_input_failure(tmp_path: Path) -> None:
    path = tmp_path / "private-evidence.jsonl"
    path.write_bytes(b"one\nsecret-value\xff\n")

    with evidence_file.open_evidence_lines(path, max_records=2) as records:
        assert next(records) == "one"
        with pytest.raises(ConfigurationError, match="Could not read the local UTF-8") as exc:
            next(records)
    assert "secret-value" not in str(exc.value)
    assert path.name not in str(exc.value)


def test_stream_closes_on_consumer_exception(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "evidence.jsonl"
    path.write_bytes(b"one\ntwo\n")
    stream = path.open("rb")
    monkeypatch.setattr(Path, "open", lambda *_args, **_kwargs: stream)
    failure = OSError("consumer failure")

    with (
        pytest.raises(OSError) as exc,
        evidence_file.open_evidence_lines(path, max_records=2) as records,
    ):
        assert next(records) == "one"
        raise failure
    assert exc.value is failure
    assert stream.closed
