from enum import Enum
from typing import Union, Optional, Callable
import logging

from dliswriter.configuration import global_config


logger = logging.getLogger(__name__)


class ValidatorEnum(str, Enum):
    """Define an enum with a converter defining ability.

    The 'make_converter' method returns a callable which verifies whether a provided value can be found among the
    enum's members or their values. It then returns the value of the relevant member or raises an error if no fitting
    member is found.

    The enum's values are expected to be strings.
    """

    value: str

    @classmethod
    def make_converter(cls, label: Optional[str] = None, allow_none: bool = False, soft: bool = False) -> Callable:
        def converter(v: Union[str, None, "ValidatorEnum"]) -> Union[str, None]:
            if allow_none and v is None:
                return None

            try:
                cls(v)
            except ValueError:
                pass
            else:
                if isinstance(v, cls):
                    return v.value
                return v

            if not isinstance(v, str):
                raise TypeError(f"Expected a str, got {type(v)}: {v}")

            if soft and not global_config.high_compat_mode:
                # the full list of allowed values is long, so it is kept out of a warning the user cannot act on
                logger.warning(f"{repr(v)} is not one of the {label or 'values'} listed in the RP66 v1 standard")
                return v

            raise ValueError(f"{repr(v)} is not one of the allowed {label or 'values'}: "
                             f"{', '.join(member.value for member in cls.__members__.values())}")

        return converter
