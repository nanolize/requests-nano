"""Response: reading a response as bytes, text or JSON, by iteration, with
its links and its error status."""

import datetime
import io
import pickle

import pytest

import requests


def response(body=b"", status=200, encoding=None, headers=None):
    r = requests.Response()
    r.status_code = status
    r.raw = io.BytesIO(body)
    r.encoding = encoding
    if headers is not None:
        r.headers = requests.structures.CaseInsensitiveDict(headers)
    return r


def test_new_response_is_empty():
    r = requests.Response()
    assert repr(r) == "<Response [None]>"
    assert r.status_code is None
    assert dict(r.headers) == {}
    assert r.raw is None
    assert r.url is None
    assert r.encoding is None
    assert r.history == []
    assert r.reason is None
    assert r.elapsed == datetime.timedelta(0)
    assert r.request is None
    assert r.next is None
    assert r.links == {}
    assert r.is_redirect is False
    assert r.is_permanent_redirect is False
    assert r.text == ""


def test_repr_shows_status_code():
    assert repr(response(status=204)) == "<Response [204]>"


@pytest.mark.parametrize(
    "status, expected",
    ((200, True), (399, True), (400, False), (499, False), (500, False), (599, False), (600, True)),
)
def test_ok_and_truth(status, expected):
    r = response(status=status)
    r.reason = "Reason"
    assert r.ok is expected
    assert bool(r) is expected
    assert r.__bool__() is expected
    assert r.__nonzero__() is expected


def test_raise_for_status_messages():
    ok = response(status=200)
    assert ok.raise_for_status() is None

    missing = response(status=404)
    missing.reason = "Not Found"
    missing.url = "http://x/a"
    with pytest.raises(requests.HTTPError) as error:
        missing.raise_for_status()
    assert str(error.value) == "404 Client Error: Not Found for url: http://x/a"
    assert error.value.response.status_code == 404

    broken = response(status=503)
    broken.reason = "é".encode()
    broken.url = "http://x/b"
    with pytest.raises(requests.HTTPError) as error:
        broken.raise_for_status()
    assert str(error.value) == "503 Server Error: é for url: http://x/b"


@pytest.mark.parametrize(
    "status, location, redirect, permanent",
    (
        (301, True, True, True),
        (302, True, True, False),
        (303, True, True, False),
        (307, True, True, False),
        (308, True, True, True),
        (304, True, False, False),
        (200, True, False, False),
        (301, False, False, False),
        (308, False, False, False),
    ),
)
def test_redirect_flags(status, location, redirect, permanent):
    headers = {"Location": "/elsewhere"} if location else {}
    r = response(status=status, headers=headers)
    assert r.is_redirect is redirect
    assert r.is_permanent_redirect is permanent


def test_content_is_read_once_and_kept():
    r = response(b"the content")
    assert r.content == b"the content"
    assert r.raw.read() == b""
    assert r.content == b"the content"
    assert response(b"").content == b""
    assert response(b"abc", status=0).content is None


def test_text_decodes_with_encoding():
    assert response("é".encode(), encoding="utf-8").text == "é"
    assert response("é".encode(), encoding="latin-1").text == "Ã©"
    # an unknown encoding falls back to utf-8 with replacement
    assert response("é".encode("latin-1"), encoding="nope").text == "�"
    assert response(b"", encoding="utf-8").text == ""
    assert response('{"a": "é"}'.encode()).text == '{"a": "é"}'


def test_apparent_encoding():
    assert response('{"a": "é"}'.encode()).apparent_encoding == "utf-8"
    assert response(b"hello").apparent_encoding == "ascii"


def test_json():
    assert response(b'{"a": [1, 2, null]}').json() == {"a": [1, 2, None]}
    assert response(b"1").json() == 1
    assert response('{"a": "é"}'.encode("utf-16")).json() == {"a": "é"}
    assert response('{"a": "é"}'.encode("latin-1"), encoding="latin-1").json() == {
        "a": "é"
    }
    assert response(b'{"a": 1.5}').json(parse_float=str) == {"a": "1.5"}


@pytest.mark.parametrize(
    "body, message",
    (
        (b"not json", "Expecting value: line 1 column 1 (char 0)"),
        (b"", "Expecting value: line 1 column 1 (char 0)"),
        (
            b"{",
            "Expecting property name enclosed in double quotes: "
            "line 1 column 2 (char 1)",
        ),
    ),
)
def test_json_rejects_invalid_body(body, message):
    with pytest.raises(requests.JSONDecodeError) as error:
        response(body).json()
    assert str(error.value) == message
    assert isinstance(error.value, requests.exceptions.InvalidJSONError)
    assert isinstance(error.value, ValueError)


def test_iter_content_chunks():
    assert list(response(b"abcdef").iter_content(4)) == [b"abcd", b"ef"]
    assert list(response(b"abc").iter_content()) == [b"a", b"b", b"c"]
    assert list(response(b"abcdef").iter_content(6)) == [b"abcdef"]
    assert list(response(b"abcdef").iter_content(None)) == [b"abcdef"]
    assert list(response(b"").iter_content(4)) == []
    decoded = response("éé".encode(), encoding="utf-8")
    assert list(decoded.iter_content(1, decode_unicode=True)) == ["é", "é"]
    undecoded = response("é".encode())
    assert list(undecoded.iter_content(1, decode_unicode=True)) == [b"\xc3", b"\xa9"]


def test_iter_content_rejects_non_integer_chunk_size():
    with pytest.raises(TypeError) as error:
        response(b"abcdef").iter_content(4.0)
    assert str(error.value) == (
        "chunk_size must be an int, it is instead a <class 'float'>."
    )


def test_iter_content_after_content_was_read_slices_it():
    r = response(b"abcdef")
    assert r.content == b"abcdef"
    assert list(r.iter_content(4)) == [b"abcd", b"ef"]
    assert list(r.iter_content(None)) == [b"abcdef"]
    assert list(r.iter_content(4)) == [b"abcd", b"ef"]


def test_stream_consumed_by_iteration_cannot_be_read_again():
    r = response(b"abcdef")
    assert list(r.iter_content(4)) == [b"abcd", b"ef"]
    with pytest.raises(requests.RequestException):
        r.iter_content(4)
    with pytest.raises(RuntimeError) as error:
        r.content
    assert str(error.value) == "The content for this response was already consumed"


def test_iterating_a_response_gives_chunks_of_128_bytes():
    body = bytes(range(256)) + b"x" * 44
    chunks = list(response(body))
    assert chunks == [body[:128], body[128:256], body[256:]]
    assert list(response(b"").__iter__()) == []


@pytest.mark.parametrize(
    "body, kwargs, expected",
    (
        (b"a\nb\r\nc", {}, [b"a", b"b", b"c"]),
        (b"a\nb\r\nc\n", {"chunk_size": 2}, [b"a", b"b", b"", b"c"]),
        (b"line one\nline two", {"chunk_size": 3}, [b"line one", b"line two"]),
        (b"a|b||c|", {"delimiter": b"|"}, [b"a", b"b", b"", b"c", b""]),
        (b"", {}, []),
        (b"no newline", {}, [b"no newline"]),
    ),
)
def test_iter_lines(body, kwargs, expected):
    assert list(response(body).iter_lines(**kwargs)) == expected


def test_iter_lines_decodes_text():
    r = response("é\nb".encode(), encoding="utf-8")
    assert list(r.iter_lines(decode_unicode=True)) == ["é", "b"]


def test_links():
    r = response(
        headers={"Link": '<http://a/1>; rel="next"; title="t", <http://a/2>'}
    )
    assert r.links == {
        "next": {"url": "http://a/1", "rel": "next", "title": "t"},
        "http://a/2": {"url": "http://a/2"},
    }
    assert response(headers={"Link": ""}).links == {}
    assert response(headers={"Other": "x"}).links == {}


class Raw(io.BytesIO):
    released = 0

    def release_conn(self):
        self.released += 1


def test_close_closes_raw_and_releases_the_connection():
    r = requests.Response()
    raw = Raw(b"abc")
    r.raw = raw
    assert r.close() is None
    assert raw.closed is True
    assert raw.released == 1


def test_close_after_content_was_read_only_releases():
    r = requests.Response()
    raw = Raw(b"abc")
    r.raw = raw
    assert r.content == b"abc"
    r.close()
    assert raw.closed is False
    assert raw.released == 1


def test_context_manager_closes_on_exit():
    r = requests.Response()
    raw = Raw(b"abc")
    r.raw = raw
    r.status_code = 200
    with r as entered:
        assert repr(entered) == "<Response [200]>"
        assert entered == r
        assert raw.closed is False
    assert raw.closed is True
    assert raw.released == 1

    other = requests.Response()
    other_raw = Raw(b"abc")
    other.raw = other_raw
    assert other.__enter__() == other
    assert other.__exit__(None, None, None) is None
    assert other_raw.closed is True


def test_getstate_reads_content_and_pickle_round_trip():
    r = response(b"abcdef", status=201, encoding="utf-8", headers={"X-A": "1"})
    r.url = "http://x/"
    r.reason = "Created"
    state = r.__getstate__()
    assert state["status_code"] == 201
    assert state["url"] == "http://x/"
    assert state["encoding"] == "utf-8"
    assert state["reason"] == "Created"
    assert dict(state["headers"]) == {"X-A": "1"}
    assert state["history"] == []
    assert state["elapsed"] == datetime.timedelta(0)
    assert state["request"] is None
    # getting the state has read the stream
    assert r.raw.read() == b""
    assert r.content == b"abcdef"

    restored = requests.Response()
    assert restored.__setstate__(state) is None
    assert restored.raw is None
    assert restored.content == b"abcdef"
    assert restored.status_code == 201
    assert restored.text == "abcdef"

    loaded = pickle.loads(pickle.dumps(r))
    assert isinstance(loaded, requests.Response)
    assert repr(loaded) == "<Response [201]>"
    assert loaded.raw is None
    assert loaded.content == b"abcdef"
    assert loaded.url == "http://x/"
    assert loaded.reason == "Created"
    assert loaded.encoding == "utf-8"
    assert loaded.headers["x-a"] == "1"
    assert loaded.ok is True
    assert list(loaded.iter_content(4)) == [b"abcd", b"ef"]
