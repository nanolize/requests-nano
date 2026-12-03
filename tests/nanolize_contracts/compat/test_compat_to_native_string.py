"""requests.utils.to_native_string: any str or bytes as the native str."""

import pytest

from requests.utils import to_native_string


@pytest.mark.parametrize(
    "value, expected",
    (
        ("T", "T"),
        (b"T", "T"),
        ("", ""),
        (b"", ""),
        ("native text", "native text"),
        (b"ascii bytes 123", "ascii bytes 123"),
        (b"\x00\x7f", "\x00\x7f"),
    ),
)
def test_default_encoding_is_ascii(value, expected):
    out = to_native_string(value)
    assert isinstance(out, str)
    assert out == expected


@pytest.mark.parametrize(
    "value, encoding, expected",
    (
        ("é".encode(), "utf-8", "é"),
        (b"\xe9", "latin-1", "é"),
        ("имя".encode("utf-16-le"), "utf-16-le", "имя"),
        (b"plain", "utf-8", "plain"),
        (b"", "utf-8", ""),
    ),
)
def test_bytes_are_decoded_with_the_given_encoding(value, encoding, expected):
    positional = to_native_string(value, encoding)
    keyword = to_native_string(value, encoding=encoding)
    assert isinstance(positional, str)
    assert positional == expected
    assert keyword == expected


@pytest.mark.parametrize("encoding", ("ascii", "utf-8", "latin-1", "utf-16"))
def test_str_is_returned_unchanged_whatever_the_encoding(encoding):
    # A str is already native: it is neither encoded nor decoded, so text that
    # the named encoding could not even represent comes back as it went in.
    assert to_native_string("пароль é ☃", encoding) == "пароль é ☃"
    assert to_native_string("", encoding) == ""


def test_non_ascii_str_passes_with_default_encoding():
    assert to_native_string("ü") == "ü"


def test_non_ascii_bytes_fail_with_default_encoding():
    with pytest.raises(UnicodeDecodeError) as excinfo:
        to_native_string("é".encode())
    assert excinfo.value.encoding == "ascii"
    assert excinfo.value.object == b"\xc3\xa9"
    assert excinfo.value.start == 0


def test_boundary_of_ascii_range():
    # 0x7f is the largest ASCII byte, 0x80 the first one beyond it.
    assert to_native_string(b"\x7f") == "\x7f"
    with pytest.raises(UnicodeDecodeError):
        to_native_string(b"\x80")
    assert to_native_string(b"\x80", "latin-1") == "\x80"


def test_bytes_invalid_for_the_given_encoding_fail():
    with pytest.raises(UnicodeDecodeError) as excinfo:
        to_native_string(b"\xff", "utf-8")
    assert excinfo.value.object == b"\xff"


def test_repeated_and_chained_calls_give_the_same_text():
    first = to_native_string(b"abc")
    second = to_native_string(b"abc")
    assert first == "abc"
    assert second == "abc"
    # The result is native already, so feeding it back changes nothing, also
    # after a call that failed in between.
    with pytest.raises(UnicodeDecodeError):
        to_native_string(b"\xff")
    assert to_native_string(first) == "abc"
    assert to_native_string(to_native_string("é".encode(), "utf-8")) == "é"
