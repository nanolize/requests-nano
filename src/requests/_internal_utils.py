import re

from .compat import builtin_str

_NAME = r"^[^:\s][^:\r\n]*\Z"
_VALUE = r"^\S[^\r\n]*\Z|^\Z"

# (name pattern, value pattern)
_HEADER_VALIDATORS_STR = (re.compile(_NAME), re.compile(_VALUE))
_HEADER_VALIDATORS_BYTE = (re.compile(_NAME.encode()), re.compile(_VALUE.encode()))
HEADER_VALIDATORS = {bytes: _HEADER_VALIDATORS_BYTE, str: _HEADER_VALIDATORS_STR}


def to_native_string(string: str | bytes, encoding: str = "ascii") -> str:
    return string if isinstance(string, builtin_str) else string.decode(encoding)


def unicode_is_ascii(u_string: str) -> bool:
    assert isinstance(u_string, str)
    return u_string.isascii()
