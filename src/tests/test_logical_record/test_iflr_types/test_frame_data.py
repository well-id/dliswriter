import numpy as np
import pytest
from pathlib import Path

from dliswriter import DLISFile
from dliswriter.logical_record.iflr_types.frame_data import FrameData, make_big_endian_dtype
from tests.common import load_dlis


def _reference_encoding(row: np.void) -> bytes:
    """Encode a structured row the way the original, per-slot implementation did (for native little-endian data)."""

    return b''.join(np.asarray(row[name]).byteswap().tobytes() for name in row.dtype.names or ())


def _make_array(dtype: np.dtype, n: int = 5) -> np.ndarray:
    arr = np.zeros(n, dtype=dtype)
    arr['a'] = np.linspace(-2.5, 7.25, n)
    arr['b'] = np.arange(3 * n).reshape(n, 3) - 4
    arr['c'] = np.arange(n) + 200
    return arr


native_dtype = np.dtype([('a', '<f8'), ('b', '<i4', (3,)), ('c', 'u1')])
padded_dtype = np.dtype({'names': ['a', 'b', 'c'], 'formats': ['<f8', ('<i4', (3,)), 'u1'],
                         'offsets': [0, 16, 32], 'itemsize': 40})
big_endian_dtype = np.dtype([('a', '>f8'), ('b', '>i4', (3,)), ('c', 'u1')])


def test_make_big_endian_dtype_is_packed() -> None:
    """Big-endian dtype has no padding and all multi-byte fields are big-endian."""

    dt = make_big_endian_dtype(padded_dtype)
    assert dt.itemsize == 8 + 3 * 4 + 1
    assert dt['a'].byteorder == '>'
    assert dt['b'].base.byteorder == '>'
    assert dt['b'].shape == (3,)


@pytest.mark.parametrize('dtype', (native_dtype, padded_dtype, big_endian_dtype))
def test_encode_rows(dtype: np.dtype) -> None:
    """Rows are encoded as packed big-endian bytes, irrespective of the source dtype's byte order and padding."""

    arr = _make_array(dtype)
    expected = [_reference_encoding(r) for r in _make_array(native_dtype)]

    assert list(FrameData.encode_rows(arr)) == expected


@pytest.mark.parametrize('dtype', (native_dtype, padded_dtype, big_endian_dtype))
def test_body_bytes_from_row_and_from_bytes_match(dtype: np.dtype) -> None:
    """FrameData produces the same body whether given a numpy row or pre-encoded bytes."""

    class MockFrame:
        obname = b'\x01\x00\x05FRAME'

    arr = _make_array(dtype)
    encoded = list(FrameData.encode_rows(arr))

    for i, row in enumerate(arr):
        from_row = FrameData(MockFrame(), i + 1, row)._make_body_bytes()  # type: ignore[arg-type]
        from_bytes = FrameData(MockFrame(), i + 1, encoded[i])._make_body_bytes()  # type: ignore[arg-type]
        assert from_row == from_bytes
        assert from_row.endswith(_reference_encoding(_make_array(native_dtype)[i]))


@pytest.mark.parametrize('dtype', (native_dtype, big_endian_dtype))
@pytest.mark.filterwarnings("ignore:'input_chunk_size' is deprecated:DeprecationWarning")
def test_big_endian_source_data_round_trip(tmp_path: Path, dtype: np.dtype) -> None:
    """Data in big-endian source arrays is written correctly (not byte-swapped twice)."""

    n = 300  # frame numbers cross the 1-byte/2-byte UVARI boundary
    arr = _make_array(dtype, n)

    df = DLISFile()
    lf = df.add_logical_file()
    lf.add_origin("ORIGIN")
    chans = [lf.add_channel(name, data=arr[name]) for name in ('a', 'b', 'c')]
    lf.add_frame("FRAME", channels=chans)
    path = tmp_path / 'be.dlis'
    df.write(path, input_chunk_size=7, output_chunk_size=2 ** 13)

    with load_dlis(path) as f:
        curves = f.frames[0].curves()
        assert np.array_equal(curves['FRAMENO'], np.arange(1, n + 1))
        for name in ('a', 'b', 'c'):
            assert np.array_equal(curves[name], arr[name])
