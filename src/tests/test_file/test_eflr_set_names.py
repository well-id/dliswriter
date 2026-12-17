"""Tests for several EFLRSet instances of the same type, distinguished by their set names, in one logical file."""

from pathlib import Path

import numpy as np
import pytest

from dliswriter import DLISFile
from dliswriter.logical_record import eflr_types
from tests.common import load_dlis


def _make_file() -> DLISFile:
    """Make a DLIS file with one logical file, one origin, and a depth channel in the default ChannelSet."""

    df = DLISFile()
    lf = df.add_logical_file()
    lf.add_origin("ORIGIN", file_set_number=1)
    lf.add_channel("DEPTH", data=np.arange(10, dtype=np.float64))
    return df


def test_sets_of_the_same_type_are_separate() -> None:
    """EFLRItems added with different set names end up in different EFLRSet instances of the same type."""

    df = _make_file()
    lf = df.logical_files[0]

    ch_a = lf.add_channel("A", data=np.arange(10, dtype=np.float64), set_name="SET_A")
    ch_b = lf.add_channel("B", data=np.arange(10, dtype=np.float64), set_name="SET_B")

    assert ch_a.parent is not ch_b.parent
    assert ch_a.parent.set_name == "SET_A"
    assert ch_b.parent.set_name == "SET_B"
    assert ch_a.parent.get_all_eflr_items() == [ch_a]
    assert ch_b.parent.get_all_eflr_items() == [ch_b]

    channel_sets = lf._eflr_sets[eflr_types.ChannelSet]
    assert sorted(str(name) for name in channel_sets) == ["None", "SET_A", "SET_B"]


def test_items_of_all_sets_of_the_type_are_retrieved() -> None:
    """get_all_items_for_set_type returns the items of every EFLRSet of that type in the logical file."""

    df = _make_file()
    lf = df.logical_files[0]

    ch_a = lf.add_channel("A", data=np.arange(10, dtype=np.float64), set_name="SET_A")
    ch_b = lf.add_channel("B", data=np.arange(10, dtype=np.float64), set_name="SET_B")

    names = [item.name for item in ch_a.parent.get_all_items_for_set_type()]
    assert names == ["DEPTH", "A", "B"]
    assert [item.name for item in ch_b.parent.get_all_items_for_set_type()] == names


def test_standalone_set_sees_only_its_own_items(channel_parent: eflr_types.ChannelSet) -> None:
    """An EFLRSet not registered with a logical file reports only the items of that set."""

    item = eflr_types.ChannelItem("Lone channel", parent=channel_parent)
    assert channel_parent.get_all_items_for_set_type() == [item]


def test_copy_numbers_differ_across_sets_of_the_same_type() -> None:
    """Items of the same name and type get different copy numbers even when they are in different sets."""

    df = _make_file()
    lf = df.logical_files[0]

    ch_1 = lf.add_channel("X", data=np.arange(10, dtype=np.float64), set_name="SET_A")
    ch_2 = lf.add_channel("X", data=np.arange(10, dtype=np.float64), set_name="SET_B")
    ch_3 = lf.add_channel("X", data=np.arange(10, dtype=np.float64), set_name="SET_B")

    assert (ch_1.copy_number, ch_2.copy_number, ch_3.copy_number) == (0, 1, 2)
    assert len({ch_1.obname, ch_2.obname, ch_3.obname}) == 3


def test_copy_numbers_are_independent_across_set_types() -> None:
    """Items of different types do not share a name space, so the same name gives copy number 0 for each type."""

    df = _make_file()
    lf = df.logical_files[0]

    ch = lf.add_channel("SAME NAME", data=np.arange(10, dtype=np.float64))
    zone = lf.add_zone("SAME NAME")

    assert ch.copy_number == 0
    assert zone.copy_number == 0


def test_copy_numbers_are_independent_across_logical_files() -> None:
    """Each logical file has its own EFLRSet instances, so copy numbers restart in every logical file."""

    df = DLISFile()
    channels = []
    for i in range(2):
        lf = df.add_logical_file(fh_identifier=str(i))
        lf.add_origin("ORIGIN", file_set_number=i + 1)
        channels.append(lf.add_channel("X", data=np.arange(10, dtype=np.float64), set_name="SET_A"))

    assert channels[0].copy_number == 0
    assert channels[1].copy_number == 0


@pytest.mark.parametrize("set_names", (("SET_A", "SET_B"), (None, "SET_B"), ("SET_A", None)))
def test_references_resolve_with_channels_of_the_same_name(tmp_path: Path, set_names: tuple) -> None:
    """A frame referencing a channel whose name is used in another set still resolves to the right channel."""

    df = _make_file()
    lf = df.logical_files[0]
    depth = lf.channels[0]

    data_1 = np.arange(10, dtype=np.float64)
    data_2 = np.arange(10, dtype=np.float64) * 10
    ch_1 = lf.add_channel("X", data=data_1, set_name=set_names[0], units="m")
    ch_2 = lf.add_channel("X", data=data_2, set_name=set_names[1], units="s")
    lf.add_frame("FRAME 1", channels=(depth, ch_1))
    lf.add_frame("FRAME 2", channels=(depth, ch_2))

    path = tmp_path / "set_names.dlis"
    df.write(path, show_progress=False)

    with load_dlis(path) as f:
        frame_1, frame_2 = f.frames
        assert [c.units for c in frame_1.channels] == [None, "m"]
        assert [c.units for c in frame_2.channels] == [None, "s"]
        assert np.array_equal(frame_1.curves()["X"], data_1)
        assert np.array_equal(frame_2.curves()["X"], data_2)
