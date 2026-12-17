import pytest
from datetime import datetime
from typing import Any, Optional, Union

from dliswriter.logical_record.eflr_types.channel import ChannelItem
from dliswriter.logical_record.eflr_types.path import PathItem, PathSet
from dliswriter.logical_record.eflr_types.frame import FrameItem
from dliswriter.logical_record.eflr_types.well_reference_point import WellReferencePointItem
from dliswriter.utils.internal.internal_enums import RepresentationCode
from dliswriter.utils.internal.types import number_type


@pytest.mark.parametrize(("name", "frm", "value", "wrp", "vertical_depth", "time"), (
        ("Path 1", "frame", ["channel1", "channel3"], "well_reference_point", 10., 12.5),
        ("PATH2", None, ["channel2"], None, -123.9, 277.),
))
def test_path_params(name: str, frm: Optional[str], value: list[str], wrp: Optional[str],
                     vertical_depth: float, time: float, request: pytest.FixtureRequest,
                     frame: FrameItem, well_reference_point: WellReferencePointItem) -> None:
    """Test creating PathItem."""

    path = PathItem(
        name,
        frame_type=request.getfixturevalue(frm) if frm else None,
        value=[request.getfixturevalue(v) for v in value],
        well_reference_point=request.getfixturevalue(wrp) if wrp else None,
        vertical_depth=vertical_depth,
        time=time,
        parent=PathSet()
    )

    assert path.name == name

    for i, n in enumerate(value):
        assert path.value.value[i] is request.getfixturevalue(value[i])

    if frm is not None:
        assert path.frame_type.value is frame

    if wrp is not None:
        assert path.well_reference_point.value is well_reference_point

    assert isinstance(path.parent, PathSet)
    assert path.parent.set_name is None


@pytest.mark.parametrize("attr_name", ("borehole_depth", "vertical_depth", "radial_drift", "angular_drift", "time"))
def test_path_coordinate_from_channel(attr_name: str, channel1: ChannelItem) -> None:
    """Test that a Path coordinate attribute accepts a ChannelItem and is written as a reference to it."""

    path = PathItem("Path", parent=PathSet(), **{attr_name: channel1})
    attr = getattr(path, attr_name)

    assert attr.value is channel1
    assert attr.representation_code is RepresentationCode.OBNAME


@pytest.mark.parametrize(("value", "expected"), ((10, 10.), (-123.9, -123.9), (0, 0.)))
def test_path_coordinate_from_number(value: number_type, expected: float) -> None:
    """Test that a Path coordinate attribute accepts a number and stores it as a float."""

    path = PathItem("Path", parent=PathSet(), borehole_depth=value)

    assert path.borehole_depth.value == expected
    assert isinstance(path.borehole_depth.value, float)
    assert path.borehole_depth.representation_code is RepresentationCode.FDOUBL


@pytest.mark.parametrize("value", ("some channel", [1, 2], object()))
def test_path_coordinate_wrong_type(value: Any) -> None:
    """Test that a Path coordinate attribute rejects a value which is neither a number nor a ChannelItem."""

    with pytest.raises(TypeError, match="Expected an EFLRItem or a number.*"):
        PathItem("Path", parent=PathSet(), borehole_depth=value)


@pytest.mark.parametrize("value", (datetime(2024, 1, 2, 3, 4, 5), "2024/01/02 03:04:05", "2024.01.02 03:04:05"))
def test_path_time_from_dtime(value: Union[str, datetime]) -> None:
    """Test that the 'time' attribute of a Path accepts a datetime object or a date-time string."""

    path = PathItem("Path", parent=PathSet(), time=value)

    assert path.time.value == datetime(2024, 1, 2, 3, 4, 5)
    assert path.time.representation_code is RepresentationCode.DTIME


def test_path_time_from_number() -> None:
    """Test that the 'time' attribute of a Path accepts an elapsed time expressed as a number."""

    path = PathItem("Path", parent=PathSet(), time=277)

    assert path.time.value == 277.
    assert path.time.representation_code is RepresentationCode.FDOUBL


@pytest.mark.parametrize("value", (object(), [1, 2]))
def test_path_time_wrong_type(value: Any) -> None:
    """Test that the 'time' attribute of a Path rejects a value of an unsupported type."""

    with pytest.raises(TypeError, match="Expected an EFLRItem, a number, or a date-time.*"):
        PathItem("Path", parent=PathSet(), time=value)


def test_path_coordinate_units() -> None:
    """Test that units can be set on a Path coordinate attribute."""

    path = PathItem("Path", parent=PathSet(), borehole_depth={"value": 10., "units": "m"})

    assert path.borehole_depth.units == "m"


def test_path_coordinate_repr_code_without_value() -> None:
    """Test that no representation code is determined for a Path coordinate attribute whose value is not set."""

    path = PathItem("Path", parent=PathSet())

    assert path.borehole_depth.value is None
    assert path.borehole_depth.representation_code is None
    assert path.time.representation_code is None
