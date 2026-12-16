import pytest

from dliswriter.logical_record.core.logical_record.logical_record_bytes import LogicalRecordBytes


def _make_bytes(n: int) -> LogicalRecordBytes:
    """Wrap n zero bytes as a logical record.

    Args:
        n   :   Number of bytes in the logical record body.

    Returns:
        A LogicalRecordBytes instance holding n bytes.
    """

    return LogicalRecordBytes(bytes(n), lr_type_struct=b'\x00', is_eflr=True)


def test_empty_record_yields_no_segments() -> None:
    """Check that a zero-length logical record produces no segments rather than an error."""

    assert list(_make_bytes(0).make_segments(8184)) == []


@pytest.mark.parametrize("n_bytes", (12, 13, 100, 8184))
def test_short_record_yields_one_segment(n_bytes: int) -> None:
    """Check that a logical record fitting in a single segment produces exactly one segment."""

    segments = list(_make_bytes(n_bytes).make_segments(8184))
    assert len(segments) == 1


@pytest.mark.parametrize("n_bytes", (8185, 20000))
def test_long_record_is_split(n_bytes: int) -> None:
    """Check that a logical record exceeding the segment body limit is split into multiple segments."""

    segments = list(_make_bytes(n_bytes).make_segments(8184))
    assert len(segments) > 1
    assert sum(size for _, size in segments) >= n_bytes
