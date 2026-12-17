from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

import numpy as np
import pytest

from dliswriter import DLISFile
from dliswriter.file.file import LogicalFile
from dliswriter.file.multi_frame_data import MultiFrameData
from dliswriter.file.writer import DLISWriter
from tests.common import load_dlis

# these tests pass the chunk size in rows, which also keeps the deprecated 'input_chunk_size' argument covered
pytestmark = pytest.mark.filterwarnings("ignore:'input_chunk_size' is deprecated:DeprecationWarning")


def _make_file(build: Callable[[LogicalFile], None], visible_record_length: Optional[int] = None) -> DLISFile:
    df = DLISFile()
    if visible_record_length:
        df.storage_unit_label.max_record_length = visible_record_length
    lf = df.add_logical_file()
    lf.add_origin("ORIGIN", creation_time=datetime(2024, 1, 1), file_set_number=1)
    build(lf)
    return df


def _write_per_record(df: DLISFile, path: Path, chunk_size: Optional[int]) -> None:
    """Write the file passing each FrameData to the writer separately (the path not using whole chunks)."""

    for lf in df.logical_files:
        lf.check_objects()
    writer = DLISWriter(path, visible_record_length=df.storage_unit_label.max_record_length)
    writer.write_storage_unit_label(df.storage_unit_label)
    writer.write_logical_records(df.generate_logical_records(chunk_size=chunk_size), output_chunk_size=None)


def _assert_same_as_per_record(tmp_path: Path, df: DLISFile, chunk_size: Optional[int]) -> Path:
    fast_path = tmp_path / 'chunks.dlis'
    df.write(fast_path, input_chunk_size=chunk_size)

    reference_path = tmp_path / 'per_record.dlis'
    _write_per_record(df, reference_path, chunk_size)

    assert fast_path.read_bytes() == reference_path.read_bytes()
    return fast_path


@pytest.mark.parametrize('n_rows', (1, 127, 128, 129, 16383, 16384, 16500))
@pytest.mark.parametrize('chunk_size', (None, 100, 127, 128, 16383))
def test_frame_number_sizes(tmp_path: Path, n_rows: int, chunk_size: Optional[int]) -> None:
    """Frame numbers crossing UVARI size boundaries (1/2/4 bytes), also within and across chunks; odd body sizes."""

    a = np.arange(n_rows, dtype=np.float32)

    def build(lf: LogicalFile) -> None:
        index = lf.add_channel("INDEX", data=a)
        flag = lf.add_channel("FLAG", data=(np.arange(n_rows) % 256).astype(np.uint8))  # 5-byte rows: padding varies
        lf.add_frame("FRAME", channels=[index, flag])

    path = _assert_same_as_per_record(tmp_path, _make_file(build), chunk_size)

    with load_dlis(path) as f:
        curves = f.frames[0].curves()
        assert np.array_equal(curves['FRAMENO'], np.arange(1, n_rows + 1))
        assert np.array_equal(curves['INDEX'], a)


@pytest.mark.parametrize('n_cols', (1, 120, 125, 126, 127, 128, 300, 1000))
@pytest.mark.parametrize('chunk_size', (None, 50))
def test_multi_segment_rows(tmp_path: Path, n_cols: int, chunk_size: Optional[int]) -> None:
    """Rows split into several segments/visible records, incl. the adjustment for a too-short last segment."""

    n_rows = 200  # frame numbers take 1 or 2 bytes
    image = np.arange(n_rows * n_cols, dtype=np.float64).reshape(n_rows, n_cols)

    def build(lf: LogicalFile) -> None:
        index = lf.add_channel("T", data=np.arange(n_rows, dtype=np.int16))
        img = lf.add_channel("IMG", data=image)
        lf.add_frame("F", channels=[index, img])

    path = _assert_same_as_per_record(tmp_path, _make_file(build, visible_record_length=1024), chunk_size)

    with load_dlis(path) as f:
        assert np.array_equal(f.frames[0].curves()['IMG'].reshape(n_rows, n_cols), image)


def test_multiple_frames(tmp_path: Path) -> None:
    """Several frames of different sizes, following other (EFLR and no-format) records."""

    def build(lf: LogicalFile) -> None:
        for i, n in enumerate((10, 300, 140)):
            ch = lf.add_channel(f"C{i}", data=np.arange(n, dtype=np.float64))
            lf.add_frame(f"FRAME{i}", channels=[ch])
        lf.add_no_format_frame_data(lf.add_no_format("NF"), "some text")

    _assert_same_as_per_record(tmp_path, _make_file(build), chunk_size=64)


def test_logical_record_too_short(tmp_path: Path) -> None:
    """Too short FrameData are rejected the same way in both paths."""

    def build(lf: LogicalFile) -> None:
        lf.add_frame("F", channels=[lf.add_channel("C", data=np.arange(5, dtype=np.uint8))])

    df = _make_file(build)

    with pytest.raises(ValueError, match="cannot be shorter than 12 bytes"):
        df.write(tmp_path / 'chunks.dlis')

    with pytest.raises(ValueError, match="cannot be shorter than 12 bytes"):
        _write_per_record(df, tmp_path / 'per_record.dlis', None)


@pytest.mark.parametrize(('first', 'n', 'expected'), (
        (1, 10, [(0, 10, 1)]),
        (1, 200, [(0, 127, 1), (127, 200, 2)]),
        (100, 20000, [(0, 28, 1), (28, 16284, 2), (16284, 20000, 4)]),
        (16384, 5, [(0, 5, 4)]),
        (2 ** 30 - 2, 5, [(0, 2, 4), (2, 5, None)]),
))
def test_split_by_uvari_size(first: int, n: int, expected: list) -> None:
    """Rows are split where the size of the frame number in UVARI changes; too large numbers are marked with None."""

    result = [(start, stop, r and r[2]) for start, stop, r in MultiFrameData._split_by_uvari_size(first, n)]
    assert result == expected
