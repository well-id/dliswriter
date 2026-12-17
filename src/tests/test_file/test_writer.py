from datetime import datetime
from pathlib import Path
from typing import Optional

import numpy as np
import pytest

from dliswriter import DLISFile
from dliswriter.file import writer
from dliswriter.file.writer import BufferedOutput, ByteWriter
from tests.common import load_dlis


def _write_file(path: Path, n_cols: int, output_chunk_size: Optional[int],
                show_progress: bool = True) -> np.ndarray:
    data = np.arange(50 * n_cols, dtype=np.float64).reshape(50, n_cols)

    df = DLISFile()
    lf = df.add_logical_file()
    lf.add_origin("ORIGIN", creation_time=datetime(2024, 1, 1), file_set_number=1)
    idx = lf.add_channel("INDEX", data=np.arange(50, dtype=np.float32))
    img = lf.add_channel("IMAGE", data=data)
    lf.add_frame("FRAME", channels=[idx, img])
    df.write(path, output_chunk_size=output_chunk_size, show_progress=show_progress)
    return data


@pytest.mark.parametrize('n_cols', (1, 10, 2000))  # 2000 cols: each row spans several visible records
@pytest.mark.parametrize('output_chunk_size', (8192, 3 * 8192 + 2, 2 ** 20))
def test_output_chunk_size_does_not_change_file(tmp_path: Path, n_cols: int, output_chunk_size: int) -> None:
    """The written bytes are the same irrespective of the size of the chunks the output is written in."""

    reference_path = tmp_path / 'reference.dlis'
    data = _write_file(reference_path, n_cols, output_chunk_size=None)

    path = tmp_path / 'chunked.dlis'
    _write_file(path, n_cols, output_chunk_size=output_chunk_size)

    assert path.read_bytes() == reference_path.read_bytes()

    with load_dlis(path) as f:
        assert np.array_equal(f.frames[0].curves()['IMAGE'].reshape(50, n_cols), data)


@pytest.mark.parametrize('as_structured_array', (True, False))
@pytest.mark.filterwarnings("ignore:'input_chunk_size' is deprecated:DeprecationWarning")
@pytest.mark.parametrize('input_chunk_size', (None, 3))
@pytest.mark.parametrize(('from_idx', 'to_idx'), ((3, 7), (0, 4), (6, None)))
def test_write_with_from_and_to_idx(tmp_path: Path, as_structured_array: bool, input_chunk_size: Optional[int],
                                    from_idx: int, to_idx: Optional[int]) -> None:
    """Only the rows between from_idx and to_idx are written, whatever the form of the source data."""

    arr = np.zeros(10, dtype=[('X', np.float64), ('Y', np.float32)])
    arr['X'] = np.arange(10)
    arr['Y'] = np.arange(10) * 10
    data = arr if as_structured_array else {'X': arr['X'], 'Y': arr['Y']}

    df = DLISFile()
    lf = df.add_logical_file()
    lf.add_origin("ORIGIN")
    lf.add_frame("FRAME", channels=[lf.add_channel("X"), lf.add_channel("Y")])
    path = tmp_path / 'subset.dlis'
    df.write(path, data=data, from_idx=from_idx, to_idx=to_idx, input_chunk_size=input_chunk_size)

    with load_dlis(path) as f:
        curves = f.frames[0].curves()
        assert np.array_equal(curves['X'], arr['X'][from_idx:to_idx])
        assert np.array_equal(curves['Y'], arr['Y'][from_idx:to_idx])


@pytest.mark.parametrize('n_channels', (1, 3))
@pytest.mark.parametrize('with_extras', (False, True))
def test_number_of_logical_records(tmp_path: Path, n_channels: int, with_extras: bool) -> None:
    """The declared number of logical records matches the records yielded; writing works also with 1-item sets."""

    df = DLISFile()
    lf = df.add_logical_file()
    lf.add_origin("ORIGIN")
    chans = [lf.add_channel(f"C{i}", data=np.arange(30, dtype=np.float64)) for i in range(n_channels)]
    lf.add_frame("FRAME", channels=chans)
    if with_extras:
        lf.add_parameter("P1")
        lf.add_parameter("P2", set_name="OTHER-SET")
        lf.add_no_format_frame_data(lf.add_no_format("NF"), "some text")

    records = df.generate_logical_records(chunk_size=None)
    assert len(records) == len(list(records))

    path = tmp_path / 'file.dlis'
    df.write(path)
    with load_dlis(path) as f:
        assert len(f.frames[0].curves()) == 30


def test_buffered_output(tmp_path: Path) -> None:
    """Bytes are passed to the writer when the buffer would overflow, and only then."""

    writer = ByteWriter(tmp_path / 'out.bin')
    output = BufferedOutput(10, writer)

    output.add_bytes(b'abcd')
    output.add_bytes(b'efgh')
    assert writer.total_size == 0  # 8 bytes fit in the buffer

    output.add_bytes(b'ijkl')  # 12 bytes would not fit - previous 8 are flushed
    assert writer.total_size == 8

    output.add_bytes(b'0123456789ABCDEF')  # larger than the buffer - flushes 'ijkl', then is written directly
    assert writer.total_size == 28

    output.add_bytes(memoryview(b'xy'))  # memoryviews are accepted, too
    assert writer.total_size == 28

    output.pass_bytes_to_writer()
    assert writer.total_size == 30
    assert (tmp_path / 'out.bin').read_bytes() == b'abcdefghijkl0123456789ABCDEFxy'


@pytest.mark.parametrize('show_progress', (True, False))
def test_show_progress_does_not_change_file(tmp_path: Path, show_progress: bool) -> None:
    """The written bytes are the same whether or not the progress bar is displayed."""

    reference_path = tmp_path / 'reference.dlis'
    _write_file(reference_path, n_cols=10, output_chunk_size=None)

    path = tmp_path / 'progress.dlis'
    _write_file(path, n_cols=10, output_chunk_size=None, show_progress=show_progress)

    assert path.read_bytes() == reference_path.read_bytes()


@pytest.mark.parametrize(('show_progress', 'n_bars'), ((True, 1), (False, 0)))
def test_progress_bar_made_only_when_requested(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                               show_progress: bool, n_bars: int) -> None:
    """A ProgressBar is made only if show_progress is True; otherwise a silent NullBar replaces it."""

    made_bars = []

    class SpyProgressBar(writer.ProgressBar):
        def __init__(self, *args: object, **kwargs: object) -> None:
            made_bars.append(self)
            super().__init__(*args, **kwargs)  # type: ignore  # arguments passed on as given

    monkeypatch.setattr(writer, 'ProgressBar', SpyProgressBar)
    _write_file(tmp_path / 'progress.dlis', n_cols=10, output_chunk_size=None, show_progress=show_progress)

    assert len(made_bars) == n_bars
