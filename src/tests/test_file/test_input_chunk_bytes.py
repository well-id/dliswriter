"""Tests for expressing the size of the input data chunks in bytes."""

from datetime import datetime
from pathlib import Path
from typing import Optional

import numpy as np
import pytest

from dliswriter import DLISFile
from dliswriter.file.multi_frame_data import MultiFrameData
from tests.common import load_dlis

N_ROWS = 50
N_COLS = 20
ROW_BYTES = (1 + N_COLS) * 8  # one float64 index column plus the image columns


def _make_file() -> tuple[DLISFile, np.ndarray]:
    """Make a DLIS file with one frame of N_ROWS rows of float64 data."""

    data = np.arange(N_ROWS * N_COLS, dtype=np.float64).reshape(N_ROWS, N_COLS)

    df = DLISFile()
    lf = df.add_logical_file()
    lf.add_origin("ORIGIN", creation_time=datetime(2024, 1, 1), file_set_number=1)
    index = lf.add_channel("INDEX", data=np.arange(N_ROWS, dtype=np.float64))
    image = lf.add_channel("IMAGE", data=data)
    lf.add_frame("FRAME", channels=[index, image])
    return df, data


@pytest.mark.parametrize("input_chunk_bytes", (ROW_BYTES, 3 * ROW_BYTES, 10 * ROW_BYTES, 10 ** 6, None))
def test_input_chunk_bytes_does_not_change_file(tmp_path: Path, input_chunk_bytes: Optional[int]) -> None:
    """The written bytes are the same irrespective of the size of the chunks the input is loaded in."""

    reference_df, data = _make_file()
    reference_path = tmp_path / "reference.dlis"
    reference_df.write(reference_path, show_progress=False)

    df, _ = _make_file()
    path = tmp_path / "chunked.dlis"
    df.write(path, input_chunk_bytes=input_chunk_bytes, show_progress=False)

    assert path.read_bytes() == reference_path.read_bytes()

    with load_dlis(path) as f:
        assert np.array_equal(f.frames[0].curves()["IMAGE"].reshape(N_ROWS, N_COLS), data)


@pytest.mark.parametrize(("input_chunk_bytes", "n_rows"), (
        (10 * ROW_BYTES, 10),
        (10 * ROW_BYTES + 1, 10),       # a partial row does not add a row to the chunk
        (ROW_BYTES, 1),
        (1, 1),                         # a single row is loaded even when it does not fit in the given size
        (10 ** 6, 10 ** 6 // ROW_BYTES),
))
def test_chunk_bytes_translated_to_rows(input_chunk_bytes: int, n_rows: int) -> None:
    """The size in bytes is translated to a number of rows using the size of one row of the frame's data."""

    df, _ = _make_file()
    logical_records = df.generate_logical_records(chunk_size=None, chunk_bytes=input_chunk_bytes,
                                                  expand_frame_data=False)
    frame_data = [lr for lr in logical_records if isinstance(lr, MultiFrameData)]

    assert len(frame_data) == 1
    assert frame_data[0]._data_source.row_bytes == ROW_BYTES
    assert frame_data[0]._chunk_rows == n_rows


def test_input_chunk_size_is_deprecated(tmp_path: Path) -> None:
    """Passing the chunk size in rows still works, but warns that the argument is deprecated."""

    df, _ = _make_file()

    with pytest.warns(DeprecationWarning, match="'input_chunk_size' is deprecated"):
        df.write(tmp_path / "rows.dlis", input_chunk_size=10, show_progress=False)


def test_input_chunk_size_and_bytes_are_exclusive(tmp_path: Path) -> None:
    """Giving both the chunk size in rows and in bytes is an error."""

    df, _ = _make_file()

    with pytest.raises(ValueError, match="'input_chunk_size' and 'input_chunk_bytes' cannot both be specified"):
        df.write(tmp_path / "both.dlis", input_chunk_size=10, input_chunk_bytes=10 ** 6, show_progress=False)


@pytest.mark.parametrize("input_chunk_bytes", (0, -1))
def test_input_chunk_bytes_must_be_positive(tmp_path: Path, input_chunk_bytes: int) -> None:
    """A chunk size in bytes which is not a positive integer is an error."""

    df, _ = _make_file()

    with pytest.raises(ValueError, match="Chunk size in bytes must be a positive integer"):
        df.write(tmp_path / "bad.dlis", input_chunk_bytes=input_chunk_bytes, show_progress=False)


@pytest.mark.parametrize("input_chunk_bytes", (10.5, "1000", True))
def test_input_chunk_bytes_must_be_an_integer(tmp_path: Path, input_chunk_bytes: object) -> None:
    """A chunk size in bytes which is not an integer is an error."""

    df, _ = _make_file()

    with pytest.raises(TypeError, match="Chunk size in bytes must be an integer"):
        df.write(tmp_path / "bad.dlis", input_chunk_bytes=input_chunk_bytes, show_progress=False)  # type: ignore
