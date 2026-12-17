"""Tests for Path objects written to a DLIS file and read back with dlisio."""

from datetime import datetime
from pathlib import Path

import numpy as np

from dliswriter import DLISFile
from tests.common import load_dlis


def _write_file_with_paths(path: Path) -> None:
    """Write a DLIS file with a frame and four Paths covering the accepted coordinate value types."""

    df = DLISFile()
    lf = df.add_logical_file()
    lf.add_origin("ORIGIN", creation_time=datetime(2024, 1, 1), file_set_number=1)
    depth = lf.add_channel("DEPTH", data=np.arange(10, dtype=np.float64), units="m")
    time = lf.add_channel("TIME", data=np.arange(10, dtype=np.float64), units="s")
    frame = lf.add_frame("FRAME", channels=(depth, time), index_type="BOREHOLE-DEPTH")
    wrp = lf.add_well_reference_point("WRP", vertical_zero="GL", coordinate_1_name="Latitude",
                                      coordinate_1_value=40.4, coordinate_2_name="Longitude",
                                      coordinate_2_value=27.8)

    lf.add_path("PATH CHANNELS", frame_type=frame, well_reference_point=wrp, value=(depth, time),
                borehole_depth=depth, time=time)
    lf.add_path("PATH NUMBERS", frame_type=frame, value=(time,), borehole_depth=12.5, time=277.)
    lf.add_path("PATH DTIME", frame_type=frame, value=(time,), time=datetime(2024, 1, 2, 3, 4, 5))
    lf.add_path("PATH DTIME STR", frame_type=frame, value=(time,), time="2024/01/02 03:04:05")

    df.write(path, show_progress=False)


def test_paths_in_file(tmp_path: Path) -> None:
    """Test that Paths with channel references, numbers, and date-times are written and read back correctly."""

    dlis_path = tmp_path / "paths.dlis"
    _write_file_with_paths(dlis_path)

    with load_dlis(dlis_path) as f:
        paths = {p.name: p for p in f.paths}
        assert sorted(paths) == ["PATH CHANNELS", "PATH DTIME", "PATH DTIME STR", "PATH NUMBERS"]

        channels_path = paths["PATH CHANNELS"]
        assert channels_path.frame.name == "FRAME"
        assert [c.name for c in channels_path.value] == ["DEPTH", "TIME"]
        assert channels_path.borehole_depth.name == "DEPTH"
        assert channels_path.time.name == "TIME"
        assert channels_path.well_reference_point.name == "WRP"

        numbers_path = paths["PATH NUMBERS"]
        assert numbers_path.borehole_depth == 12.5
        assert numbers_path.time == 277.

        # write_struct_dtime converts the date-time to UTC, so only the UTC equivalent is compared
        expected = datetime(2024, 1, 2, 3, 4, 5).astimezone().utctimetuple()
        for name in ("PATH DTIME", "PATH DTIME STR"):
            assert paths[name].time.utctimetuple() == expected


def test_frame_data_unaffected_by_paths(tmp_path: Path) -> None:
    """Test that the frame data of a file containing Paths is still readable."""

    dlis_path = tmp_path / "paths.dlis"
    _write_file_with_paths(dlis_path)

    with load_dlis(dlis_path) as f:
        curves = f.frames[0].curves()
        assert np.array_equal(curves["DEPTH"], np.arange(10, dtype=np.float64))
        assert np.array_equal(curves["TIME"], np.arange(10, dtype=np.float64))


MAIN_ORIGIN = 23
OTHER_ORIGIN = 11


def _write_file_with_two_origins(path: Path) -> None:
    """Write a DLIS file whose Path belongs to one origin and references Channels of another.

    The file also holds two Channels named DEPTH, one per origin, to check that a reference picks the right one.
    """

    df = DLISFile()
    lf = df.add_logical_file()
    lf.add_origin("MAIN ORIGIN", creation_time=datetime(2024, 1, 1), file_set_number=1,
                  origin_reference=MAIN_ORIGIN)
    lf.add_origin("OTHER ORIGIN", creation_time=datetime(2024, 1, 1), file_set_number=2,
                  origin_reference=OTHER_ORIGIN)

    depth = lf.add_channel("DEPTH", data=np.arange(10, dtype=np.float64), units="m")
    time = lf.add_channel("TIME", data=np.arange(10, dtype=np.float64), units="s",
                          origin_reference=OTHER_ORIGIN)
    # same name as the Channel above, but of the other origin; kept out of the frame, whose data are keyed by name
    other_depth = lf.add_channel("DEPTH", units="in", origin_reference=OTHER_ORIGIN)

    frame = lf.add_frame("FRAME", channels=(depth, time), index_type="BOREHOLE-DEPTH")
    lf.add_path("PATH", frame_type=frame, value=(time,), borehole_depth=other_depth, time=time)

    df.write(path, show_progress=False)


def test_path_references_channel_of_another_origin(tmp_path: Path) -> None:
    """Test that a Path of one origin resolves to the Channels of another origin it references."""

    dlis_path = tmp_path / "cross_origin.dlis"
    _write_file_with_two_origins(dlis_path)

    with load_dlis(dlis_path) as f:
        path = f.paths[0]

        assert path.origin == MAIN_ORIGIN
        assert [(c.name, c.origin) for c in path.value] == [("TIME", OTHER_ORIGIN)]
        assert (path.time.name, path.time.origin) == ("TIME", OTHER_ORIGIN)


def test_path_reference_picks_the_channel_of_the_right_origin(tmp_path: Path) -> None:
    """Test that a reference to one of two Channels sharing a name resolves by origin, not by name alone."""

    dlis_path = tmp_path / "cross_origin.dlis"
    _write_file_with_two_origins(dlis_path)

    with load_dlis(dlis_path) as f:
        depths = sorted((c for c in f.channels if c.name == "DEPTH"), key=lambda c: c.origin)
        assert [(c.origin, c.units) for c in depths] == [(OTHER_ORIGIN, "in"), (MAIN_ORIGIN, "m")]

        borehole_depth = f.paths[0].borehole_depth
        assert (borehole_depth.origin, borehole_depth.units) == (OTHER_ORIGIN, "in")


def test_frame_of_a_cross_origin_path_still_reads(tmp_path: Path) -> None:
    """Test that the frame referenced by a cross-origin Path keeps its channels and data."""

    dlis_path = tmp_path / "cross_origin.dlis"
    _write_file_with_two_origins(dlis_path)

    with load_dlis(dlis_path) as f:
        frame = f.frames[0]
        assert [(c.name, c.origin) for c in frame.channels] == [("DEPTH", MAIN_ORIGIN), ("TIME", OTHER_ORIGIN)]
        assert np.array_equal(frame.curves()["DEPTH"], np.arange(10, dtype=np.float64))
