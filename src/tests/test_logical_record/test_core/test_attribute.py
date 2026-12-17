import logging

import numpy as np
import pytest
from datetime import datetime, timedelta
from typing import Any, Generator

from dliswriter.logical_record.core.attribute import (Attribute, DTimeAttribute, EFLRAttribute,
                                                      EFLROrNumericAttribute, NumericAttribute)
from dliswriter.utils.internal.internal_enums import RepresentationCode


@pytest.fixture
def attr() -> Generator:
    """Basic mock attribute for tests."""

    yield Attribute('some_attribute')


@pytest.mark.parametrize(("val", "unit"), (("m", 'm'), ("in", 'in')))
def test_setting_unit(attr: Attribute, val: str, unit: str) -> None:
    """Test that attribute units are set correctly."""

    attr.units = val
    assert attr.units is unit


def test_clearing_unit(attr: Attribute) -> None:
    """Test that removing a previously defined unit works correctly."""

    attr.units = None
    assert attr.units is None


@pytest.mark.parametrize("dts", ("2050/03/21 15:30:00", "2003.12.31 09:30:00"))
def test_parse_dtime(dts: str) -> None:
    """Check that correctly formatted date-time strings are parsed correctly."""

    dt = DTimeAttribute.parse_dtime(dts)
    assert isinstance(dt, datetime)


@pytest.mark.parametrize("dts", ("2050/21/03 15:30:00", "2050.03.02 15:30"))
def test_parse_dtime_wrong_format(dts: str) -> None:
    """Check that a ValueError is raised if a provided date-time string does not follow any of the allowed formats."""

    with pytest.raises(ValueError, match=".*does not conform to any of the allowed formats.*"):
        DTimeAttribute.parse_dtime(dts)


@pytest.mark.parametrize("dts", (object(), timedelta(seconds=12)))
def test_parse_dtime_wrong_type(dts: Any) -> None:
    """Check that a TypeError is raised if the provided date-time string is not actually a string."""

    with pytest.raises(TypeError, match="Expected a str.*"):
        DTimeAttribute.parse_dtime(dts)


@pytest.mark.parametrize(("value", "rc"), (
        (12, RepresentationCode.SLONG),
        (12.5, RepresentationCode.FDOUBL),
        ("abc", RepresentationCode.ASCII),
        (datetime(2024, 1, 2), RepresentationCode.DTIME),
        (np.float32(1.5), RepresentationCode.FSINGL),
))
def test_repr_code_determined_from_single_value(value: Any, rc: RepresentationCode) -> None:
    """Test that the representation code of a single-valued Attribute is determined from its value."""

    attr = Attribute('some_attribute', value=value)
    assert attr.representation_code is rc


@pytest.mark.parametrize(("value", "rc"), (
        ([1, 2, 3], RepresentationCode.SLONG),
        ([1.5, 2.5], RepresentationCode.FDOUBL),
        (["a", "bc"], RepresentationCode.ASCII),
        ((1, 2.5), RepresentationCode.FDOUBL),  # a common code is found for mixed numbers
        ([1], RepresentationCode.SLONG),
))
def test_repr_code_determined_from_multiple_values(value: Any, rc: RepresentationCode) -> None:
    """Test that the representation code of a multivalued Attribute is determined from all of its values."""

    attr = Attribute('some_attribute', multivalued=True)
    attr.value = value
    assert attr.representation_code is rc


def test_repr_code_determined_from_nested_values() -> None:
    """Test that the representation code of a multidimensional Attribute is determined from the flattened values."""

    attr = Attribute('some_attribute', multivalued=True, multidimensional=True)
    attr.value = [[1, 2], [3.5, 4]]
    assert attr.representation_code is RepresentationCode.FDOUBL


@pytest.mark.parametrize("value", (None, [], ()))
def test_repr_code_not_determined_without_values(value: Any) -> None:
    """Test that no representation code is determined for an Attribute whose value is not set or is empty."""

    attr = Attribute('some_attribute', multivalued=True, value=value)
    assert attr.representation_code is None


def test_repr_code_not_determined_for_mixed_types(caplog: pytest.LogCaptureFixture) -> None:
    """Test that no representation code is determined if no single code fits all the values of an Attribute."""

    attr = Attribute('some_attribute', multivalued=True)
    attr.value = [1, "abc"]

    with caplog.at_level(logging.WARNING):
        assert attr.representation_code is None

    assert "Cannot determine a common representation code" in caplog.text


def test_explicit_repr_code_takes_precedence() -> None:
    """Test that a representation code given at init is used instead of one determined from the value."""

    attr = Attribute('some_attribute', representation_code=RepresentationCode.FSINGL, value=12.5)

    assert attr.representation_code is RepresentationCode.FSINGL
    assert attr.inferred_representation_code is RepresentationCode.FDOUBL


def test_repr_code_invalid_for_attribute_type() -> None:
    """Test that determining a representation code outside those valid for the Attribute subclass is an error."""

    attr = NumericAttribute('some_attribute')
    attr._value = "abc"  # the converter would reject this value, so it is set directly

    with pytest.raises(RuntimeError, match=".*is not of valid type for attribute type NumericAttribute"):
        attr.representation_code


def test_eflr_or_numeric_attribute_cannot_be_multivalued() -> None:
    """Test that an EFLROrNumericAttribute rejects being set up as multivalued."""

    with pytest.raises(ValueError, match="EFLROrNumericAttribute cannot be multivalued"):
        EFLROrNumericAttribute('some_attribute', multivalued=True)


def test_eflr_or_numeric_attribute_rejects_converter() -> None:
    """Test that an EFLROrNumericAttribute rejects a custom converter, as EFLRAttribute does."""

    with pytest.raises(TypeError, match="EFLROrNumericAttribute does not accept 'converter' argument"):
        EFLROrNumericAttribute('some_attribute', converter=float)


def test_eflr_or_numeric_attribute_accepts_units() -> None:
    """Test that an EFLROrNumericAttribute accepts units, unlike the EFLRAttribute it inherits from."""

    attr = EFLROrNumericAttribute('some_attribute', units='m')
    assert attr.units == 'm'


@pytest.mark.parametrize(("kwarg", "value"), (('converter', float), ('units', 'm')))
def test_eflr_attribute_rejects_converter_and_units(kwarg: str, value: Any) -> None:
    """Test that a plain EFLRAttribute still rejects both a custom converter and units."""

    with pytest.raises(TypeError, match=f"EFLRAttribute does not accept '{kwarg}' argument"):
        EFLRAttribute('some_attribute', **{kwarg: value})
