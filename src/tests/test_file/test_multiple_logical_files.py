from pathlib import Path

import numpy as np
import pytest
from dlisio import dlis    # type: ignore  # untyped library

from dliswriter import DLISFile
from dliswriter.file.file import LogicalFile


def _add_contents(lf: LogicalFile, suffix: str, n_rows: int, origin_reference: int) -> None:
    lf.add_origin(f"ORIGIN{suffix}", origin_reference=origin_reference, file_set_number=origin_reference)
    lf.add_parameter(f"PARAM{suffix}")
    index = lf.add_channel(f"INDEX{suffix}", data=np.arange(n_rows, dtype=np.float64))
    values = lf.add_channel(f"VALUES{suffix}", data=np.arange(n_rows, dtype=np.int16) * origin_reference)
    lf.add_frame(f"FRAME{suffix}", channels=[index, values])


@pytest.mark.filterwarnings("ignore:'input_chunk_size' is deprecated:DeprecationWarning")
@pytest.mark.parametrize('chunk_size', (None, 5))
def test_objects_and_data_separate(tmp_path: Path, chunk_size: int) -> None:
    """Each logical file contains its own objects and data only, referring to its own origin."""

    df = DLISFile()
    _add_contents(df.add_logical_file(fh_sequence_number=1), '1', n_rows=20, origin_reference=1)
    _add_contents(df.add_logical_file(fh_sequence_number=2), '2', n_rows=14, origin_reference=2)

    path = tmp_path / 'two_logical_files.dlis'
    df.write(path, input_chunk_size=chunk_size)

    with dlis.load(path) as files:
        assert len(files) == 2

        for f, suffix, n_rows, origin_reference in zip(files, ('1', '2'), (20, 14), (1, 2)):
            assert [o.name for o in f.origins] == [f"ORIGIN{suffix}"]
            assert [p.name for p in f.parameters] == [f"PARAM{suffix}"]
            assert [c.name for c in f.channels] == [f"INDEX{suffix}", f"VALUES{suffix}"]
            assert [fr.name for fr in f.frames] == [f"FRAME{suffix}"]

            for obj in (*f.parameters, *f.channels, *f.frames):
                assert obj.origin == origin_reference

            curves = f.frames[0].curves()
            assert np.array_equal(curves[f"INDEX{suffix}"], np.arange(n_rows))
            assert np.array_equal(curves[f"VALUES{suffix}"], np.arange(n_rows) * origin_reference)


def test_same_names_in_different_logical_files(tmp_path: Path) -> None:
    """Objects in different logical files can have the same names (logical files are independent)."""

    df = DLISFile()
    for i, n_rows in enumerate((10, 7)):
        lf = df.add_logical_file(fh_sequence_number=i + 1)
        lf.add_origin("ORIGIN", origin_reference=i + 1, file_set_number=i + 1)
        ch = lf.add_channel("DEPTH", data=np.arange(n_rows, dtype=np.float32) + 100 * i)
        lf.add_frame("MAIN", channels=[ch])

    path = tmp_path / 'same_names.dlis'
    df.write(path)

    with dlis.load(path) as files:
        for i, (f, n_rows) in enumerate(zip(files, (10, 7))):
            assert [c.name for c in f.channels] == ["DEPTH"]
            assert np.array_equal(f.frames[0].curves()["DEPTH"], np.arange(n_rows) + 100 * i)


def test_default_origin_reference_per_logical_file() -> None:
    """Items without an explicit origin reference get the one of their own logical file's defining origin."""

    df = DLISFile()
    lf1 = df.add_logical_file()
    ch1 = lf1.add_channel("C1")
    lf1.add_origin("O1", origin_reference=5)

    lf2 = df.add_logical_file()
    ch2 = lf2.add_channel("C2")
    lf2.add_origin("O2", origin_reference=9)
    ch3 = lf2.add_channel("C3")

    assert lf1.default_origin_reference == 5
    assert lf2.default_origin_reference == 9
    assert ch1.origin_reference == 5
    assert ch2.origin_reference == 9
    assert ch3.origin_reference == 9
