"""Tests for the converters made by ValidatorEnum subclasses, e.g. Unit."""

import logging
from typing import Generator

import pytest

from dliswriter.configuration import global_config
from dliswriter.utils.enums import Unit


@pytest.fixture
def high_compat_mode() -> Generator:
    """Turn high-compatibility mode on for the duration of a test."""

    previous = global_config.high_compat_mode
    global_config.high_compat_mode = True
    yield
    global_config.high_compat_mode = previous


@pytest.mark.parametrize(("value", "expected"), (("m", "m"), (Unit.METER, "m"), ("degC", "degC")))
def test_allowed_unit(value: str, expected: str) -> None:
    """Test that an allowed unit is accepted and returned as a string."""

    converter = Unit.make_converter("units", soft=True, allow_none=True)
    assert converter(value) == expected


def test_unknown_unit_warning_is_short(caplog: pytest.LogCaptureFixture) -> None:
    """Test that the warning about an unlisted unit does not repeat the full list of the allowed units."""

    converter = Unit.make_converter("units", soft=True, allow_none=True)

    with caplog.at_level(logging.WARNING):
        assert converter("ohm.m") == "ohm.m"

    assert len(caplog.records) == 1
    message = caplog.records[0].message
    assert message == "'ohm.m' is not one of the units listed in the RP66 v1 standard"
    assert len(message) < 100


def test_unknown_unit_error_lists_the_allowed_units() -> None:
    """Test that the error raised for an unlisted unit still names the allowed units."""

    converter = Unit.make_converter("units")

    with pytest.raises(ValueError, match="'ohm.m' is not one of the allowed units: .*"):
        converter("ohm.m")


def test_unknown_unit_raises_in_high_compat_mode(high_compat_mode: None) -> None:
    """Test that in high-compatibility mode an unlisted unit is an error even for a soft converter."""

    converter = Unit.make_converter("units", soft=True, allow_none=True)

    with pytest.raises(ValueError, match="'ohm.m' is not one of the allowed units: .*"):
        converter("ohm.m")
