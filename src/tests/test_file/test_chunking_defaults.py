"""Tests for the default sizes of the input data chunks and of the output byte buffer."""

from datetime import datetime
from pathlib import Path

import numpy as np
import pytest

from dliswriter import DLISFile
from dliswriter.file import file as file_module
from dliswriter.file import writer as writer_module
from dliswriter.utils.source_data_wrappers import SourceDataWrapper
from tests.common import load_dlis

N_ROWS = 60
N_COLS = 16
ROW_BYTES = (1 + N_COLS) * 8

ALL_IN_ONE_CHUNK = N_ROWS * ROW_BYTES * 10  # a budget comfortably larger than the whole data table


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


def test_defaults_are_bounded() -> None:
    """Both defaults are positive sizes in bytes, so neither the input nor the output is loaded without a bound."""

    assert 0 < file_module.DEFAULT_INPUT_CHUNK_BYTES < 2 ** 30
    assert 0 < writer_module.DEFAULT_OUTPUT_CHUNK_SIZE < 2 ** 30


def test_default_chunking_does_not_change_file(tmp_path: Path) -> None:
    """A file written with the default chunk sizes is identical to one written in a single chunk."""

    reference_df, data = _make_file()
    reference_path = tmp_path / "single_chunk.dlis"
    reference_df.write(reference_path, input_chunk_bytes=ALL_IN_ONE_CHUNK,
                       output_chunk_size=ALL_IN_ONE_CHUNK, show_progress=False)

    df, _ = _make_file()
    path = tmp_path / "defaults.dlis"
    df.write(path, show_progress=False)

    assert path.read_bytes() == reference_path.read_bytes()

    with load_dlis(path) as f:
        assert np.array_equal(f.frames[0].curves()["IMAGE"].reshape(N_ROWS, N_COLS), data)


def _count_loaded_chunks(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Make SourceDataWrapper count the chunks it loads. Return the (single-element) list holding the count."""

    count = [0]
    original = SourceDataWrapper.load_chunk

    def counting_load_chunk(self: SourceDataWrapper, start: int, stop: object) -> np.ndarray:
        count[0] += 1
        return original(self, start, stop)  # type: ignore  # signature matches the wrapped method

    monkeypatch.setattr(SourceDataWrapper, "load_chunk", counting_load_chunk)
    return count


def test_default_input_chunk_bytes_is_applied(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """With no input chunk size given, the default budget is used and the data are loaded in several chunks."""

    monkeypatch.setattr(file_module, "DEFAULT_INPUT_CHUNK_BYTES", 10 * ROW_BYTES)
    count = _count_loaded_chunks(monkeypatch)

    df, _ = _make_file()
    df.write(tmp_path / "defaults.dlis", show_progress=False)

    assert count[0] == N_ROWS // 10


def test_explicit_input_chunk_bytes_overrides_the_default(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A given input chunk size is used instead of the default."""

    monkeypatch.setattr(file_module, "DEFAULT_INPUT_CHUNK_BYTES", 10 * ROW_BYTES)
    count = _count_loaded_chunks(monkeypatch)

    df, _ = _make_file()
    df.write(tmp_path / "explicit.dlis", input_chunk_bytes=ALL_IN_ONE_CHUNK, show_progress=False)

    assert count[0] == 1


def test_default_output_chunk_size_is_applied(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """With no output chunk size given, the default buffer is used and the bytes are written in several batches."""

    monkeypatch.setattr(writer_module, "DEFAULT_OUTPUT_CHUNK_SIZE", 8192)

    writes = [0]
    original = writer_module.ByteWriter.write_bytes

    def counting_write_bytes(self: writer_module.ByteWriter, bts: object, size: object = None) -> None:
        writes[0] += 1
        original(self, bts, size)  # type: ignore  # signature matches the wrapped method

    monkeypatch.setattr(writer_module.ByteWriter, "write_bytes", counting_write_bytes)

    df, _ = _make_file()
    path = tmp_path / "defaults.dlis"
    df.write(path, show_progress=False)

    # one write for the storage unit label, then several for the buffered output
    assert writes[0] > 2
    assert path.stat().st_size > 8192
