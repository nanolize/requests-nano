"""Original tests of tests/test_requests.py that reached past the public
interface (a private helper, private attributes, a mock, setattr, the test
file's own path), written again with the same inputs and expected values
through public names only."""

import io

import pytest
import urllib3

import requests
from requests.exceptions import (
    ChunkedEncodingError,
    ConnectionError,
    ContentDecodingError,
    UnrewindableBodyError,
)
from requests.exceptions import SSLError as RequestsSSLError


def httpbin(*suffix):
    # The original takes http://127.0.0.1:<random port>/<suffix> from a fixture
    # and sends nothing to it.
    return "http://127.0.0.1:8080/" + "/".join(suffix)


@pytest.mark.parametrize(
    "username, password, expected",
    (
        # expected: what requests.auth._basic_auth_str(username, password) gives
        ("user", "pass", "Basic dXNlcjpwYXNz"),
        ("имя".encode(), "пароль".encode(), "Basic 0LjQvNGPOtC/0LDRgNC+0LvRjA=="),
        (42, 42, "Basic NDI6NDI="),
        (None, None, "Basic Tm9uZTpOb25l"),
    ),
)
def test_set_basicauth(username, password, expected):
    auth = (username, password)
    url = httpbin("get")

    r = requests.Request("GET", url, auth=auth)
    p = r.prepare()

    assert p.headers["Authorization"] == expected


def test_unicode_multipart_post_fieldnames(tmp_path):
    filename = tmp_path / "test_requests.py"
    filename.write_bytes(b'"""Tests for Requests."""\n\nimport requests\n')
    with open(filename, "rb") as f:
        r = requests.Request(
            method="POST",
            url=httpbin("post"),
            data={b"stuff": "elixr"},
            files={"file": ("test_requests.py", f)},
        )
        prep = r.prepare()

    assert b'name="stuff"' in prep.body
    assert b"name=\"b'stuff'\"" not in prep.body


def test_response_is_iterable():
    class Raw(io.StringIO):
        def read(self, amt, decode_content=None):
            return super().read(amt)

    r = requests.Response()
    raw = Raw("abc")
    r.raw = raw
    assert next(iter(r))
    raw.close()


def test_response_decode_unicode():
    """When called with decode_unicode, Response.iter_content should always
    return unicode.
    """
    # content already consumed: read through the public property
    r = requests.Response()
    r.raw = io.BytesIO(b"the content")
    assert r.content == b"the content"
    r.encoding = "ascii"

    chunks = r.iter_content(decode_unicode=True)
    assert all(isinstance(chunk, str) for chunk in chunks)

    # also for streaming
    r = requests.Response()
    r.raw = io.BytesIO(b"the content")
    r.encoding = "ascii"
    chunks = r.iter_content(decode_unicode=True)
    assert all(isinstance(chunk, str) for chunk in chunks)


@pytest.mark.parametrize(
    "exception, args, expected",
    (
        (urllib3.exceptions.ProtocolError, tuple(), ChunkedEncodingError),
        (urllib3.exceptions.DecodeError, tuple(), ContentDecodingError),
        (urllib3.exceptions.ReadTimeoutError, (None, "", ""), ConnectionError),
        (urllib3.exceptions.SSLError, tuple(), RequestsSSLError),
    ),
)
def test_iter_content_wraps_exceptions(exception, args, expected):
    class Raw:
        def stream(self, *stream_args, **stream_kwargs):
            raise exception(*args)

    r = requests.Response()
    r.raw = Raw()

    with pytest.raises(expected):
        next(r.iter_content(1024))


def test_rewind_body():
    data = io.BytesIO(b"the data")
    prep = requests.Request("GET", "http://example.com", data=data).prepare()
    assert prep.body.read() == b"the data"

    # the data has all been read
    assert prep.body.read() == b""

    # rewind it back
    requests.utils.rewind_body(prep)
    assert prep.body.read() == b"the data"


def test_rewind_partially_read_body():
    data = io.BytesIO(b"the data")
    data.read(4)  # read some data
    prep = requests.Request("GET", "http://example.com", data=data).prepare()
    assert prep.body.read() == b"data"

    # the data has all been read
    assert prep.body.read() == b""

    # rewind it back
    requests.utils.rewind_body(prep)
    assert prep.body.read() == b"data"


def test_rewind_body_no_seek():
    class BadFileObj:
        def __init__(self, data):
            self.data = data

        def tell(self):
            return 0

        def __iter__(self):
            return

    data = BadFileObj("the data")
    prep = requests.Request("GET", "http://example.com", data=data).prepare()

    with pytest.raises(UnrewindableBodyError) as e:
        requests.utils.rewind_body(prep)

    assert "Unable to rewind request body" in str(e)


def test_rewind_body_failed_seek():
    class BadFileObj:
        def __init__(self, data):
            self.data = data

        def tell(self):
            return 0

        def seek(self, pos, whence=0):
            raise OSError()

        def __iter__(self):
            return

    data = BadFileObj("the data")
    prep = requests.Request("GET", "http://example.com", data=data).prepare()

    with pytest.raises(UnrewindableBodyError) as e:
        requests.utils.rewind_body(prep)

    assert "error occurred when rewinding request body" in str(e)


def test_rewind_body_failed_tell():
    class BadFileObj:
        def __init__(self, data):
            self.data = data

        def tell(self):
            raise OSError()

        def __iter__(self):
            return

    data = BadFileObj("the data")
    prep = requests.Request("GET", "http://example.com", data=data).prepare()

    with pytest.raises(UnrewindableBodyError) as e:
        requests.utils.rewind_body(prep)

    assert "Unable to rewind request body" in str(e)
