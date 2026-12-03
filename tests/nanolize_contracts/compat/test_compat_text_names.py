"""The text names requests.compat keeps, and the modules it chooses.

str, bytes and builtin_str are the built-in types, is_urllib3_1 tells the
major version of the installed urllib3, JSONDecodeError is the error of the
JSON module in use (simplejson where it is installed, json otherwise) and
requests.packages.chardet is the character detection library in use (chardet
where it is installed, charset_normalizer otherwise).
"""

import io

import pytest
import urllib3

import requests
from requests import compat
from requests.adapters import HTTPAdapter
from requests.utils import super_len, to_native_string

try:
    import simplejson as chosen_json
except ImportError:
    import json as chosen_json


def detection_library_name():
    try:
        import chardet

        return chardet.__name__
    except ImportError:
        pass
    try:
        import charset_normalizer

        return charset_normalizer.__name__
    except ImportError:
        return None


def response_with_body(body, content_type="application/json"):
    raw = urllib3.HTTPResponse(
        body=io.BytesIO(body),
        status=200,
        headers={"Content-Type": content_type},
        preload_content=False,
    )
    request = requests.Request("GET", "http://example.com/").prepare()
    return HTTPAdapter().build_response(request, raw)


def test_str_names_are_the_builtin_str():
    assert compat.str == str
    assert compat.builtin_str == str
    assert compat.str() == ""
    assert compat.str(12) == "12"
    assert compat.str(b"ab", "ascii") == "ab"
    assert compat.builtin_str(3.5) == "3.5"
    assert compat.builtin_str(b"\xc3\xa9", "utf-8") == "é"
    assert isinstance("text", compat.str)
    assert isinstance("text", compat.builtin_str)
    assert not isinstance(b"raw", compat.str)
    assert not isinstance(b"raw", compat.builtin_str)


def test_bytes_name_is_the_builtin_bytes():
    assert compat.bytes == bytes
    assert compat.bytes() == b""
    assert compat.bytes(3) == b"\x00\x00\x00"
    assert compat.bytes("é", "utf-8") == b"\xc3\xa9"
    assert compat.bytes([65, 66]) == b"AB"
    assert isinstance(b"raw", compat.bytes)
    assert not isinstance("text", compat.bytes)


@pytest.mark.parametrize("value", ("T", b"T", "", b""))
def test_native_string_is_a_builtin_str(value):
    out = to_native_string(value)
    assert isinstance(out, compat.builtin_str)
    assert isinstance(out, compat.str)
    assert not isinstance(out, compat.bytes)


def test_content_length_header_is_a_builtin_str():
    prepared = requests.Request("POST", "http://example.com/", data="abc").prepare()
    assert isinstance(prepared.headers["Content-Length"], compat.builtin_str)
    assert prepared.headers["Content-Length"] == "3"


def test_is_urllib3_1_follows_the_installed_urllib3():
    major = int(urllib3.__version__.split(".")[0])
    assert isinstance(compat.is_urllib3_1, bool)
    assert compat.is_urllib3_1 == (major == 1)


def test_is_urllib3_1_decides_how_text_is_measured():
    # urllib3 1.x sends a str body as latin-1, one byte a character; later
    # versions send it as UTF-8, and its length is counted in those bytes.
    assert super_len("é") == (1 if compat.is_urllib3_1 else 2)
    assert super_len("abc") == 3


def test_json_decode_error_is_the_one_of_the_chosen_json_module():
    assert compat.JSONDecodeError == chosen_json.JSONDecodeError
    assert issubclass(compat.JSONDecodeError, ValueError)
    with pytest.raises(compat.JSONDecodeError) as excinfo:
        chosen_json.loads("{")
    assert excinfo.value.doc == "{"
    assert excinfo.value.pos == 1


def test_json_decode_error_carries_message_document_and_position():
    error = compat.JSONDecodeError("Expecting value", "ab\ncd", 4)
    assert error.msg == "Expecting value"
    assert error.doc == "ab\ncd"
    assert error.pos == 4
    assert error.lineno == 2
    assert error.colno == 2
    assert str(error) == "Expecting value: line 2 column 2 (char 4)"


def test_requests_json_error_is_a_compat_json_decode_error():
    assert issubclass(requests.JSONDecodeError, compat.JSONDecodeError)
    assert issubclass(requests.exceptions.JSONDecodeError, compat.JSONDecodeError)

    response = response_with_body(b"not json")
    with pytest.raises(compat.JSONDecodeError) as excinfo:
        response.json()
    assert isinstance(excinfo.value, requests.JSONDecodeError)
    assert excinfo.value.doc == "not json"
    assert excinfo.value.pos == 0
    assert excinfo.value.lineno == 1
    assert excinfo.value.colno == 1
    # The body stays readable after the failure, and fails the same way again.
    assert response.content == b"not json"
    with pytest.raises(compat.JSONDecodeError):
        response.json()


def test_valid_json_is_decoded_by_the_chosen_module():
    body = b'{"a": [1, 2.5, null], "b": "\\u00e9"}'
    response = response_with_body(body)
    assert response.json() == {"a": [1, 2.5, None], "b": "é"}
    assert response.json() == chosen_json.loads(body.decode("utf-8"))


def test_packages_chardet_is_the_detection_library_in_use():
    expected = detection_library_name()
    chardet = requests.packages.chardet
    if expected is None:
        assert chardet is None
    else:
        assert chardet.__name__ == expected
        assert chardet.detect(b"hello world")["encoding"] == "ascii"
        assert chardet.detect("привет мир, как дела".encode())["encoding"] == "utf-8"


@pytest.mark.parametrize(
    "body, encoding",
    (
        (b"hello world", "ascii"),
        ("привет мир, как дела".encode(), "utf-8"),
    ),
)
def test_apparent_encoding_comes_from_the_detection_library(body, encoding):
    response = response_with_body(body, content_type="application/octet-stream")
    chardet = requests.packages.chardet
    if chardet is None:
        assert response.apparent_encoding == "utf-8"
    else:
        assert response.apparent_encoding == chardet.detect(body)["encoding"]
        assert response.apparent_encoding == encoding
