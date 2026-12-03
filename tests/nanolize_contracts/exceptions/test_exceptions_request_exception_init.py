"""What RequestException and its subclasses keep of the arguments they are made with."""

import io

import pytest
import urllib3

import requests
import requests.exceptions
from requests.adapters import HTTPAdapter


def prepared(url="http://example.com/a", method="GET"):
    return requests.Request(method, url).prepare()


def response_for(request, status=404):
    """A Response that carries ``request``, built as the adapter builds one."""
    raw = urllib3.HTTPResponse(
        body=io.BytesIO(b""), status=status, preload_content=False
    )
    return HTTPAdapter().build_response(request, raw)


def test_without_arguments_request_and_response_are_none():
    error = requests.RequestException()
    assert error.request is None
    assert error.response is None
    assert error.args == ()
    assert str(error) == ""
    assert repr(error) == "RequestException()"


def test_message_is_kept_as_the_only_argument():
    error = requests.exceptions.RequestException("something broke")
    assert error.args == ("something broke",)
    assert str(error) == "something broke"
    assert repr(error) == "RequestException('something broke')"
    assert error.request is None
    assert error.response is None


def test_request_keyword_is_kept_and_not_passed_on_as_argument():
    request = prepared()
    error = requests.ConnectionError("down", request=request)
    assert error.request == request
    assert error.request.url == "http://example.com/a"
    assert error.response is None
    assert error.args == ("down",)
    assert str(error) == "down"


def test_request_keyword_takes_an_unprepared_request():
    request = requests.Request("POST", "http://example.com/form")
    error = requests.exceptions.InvalidHeader("bad header", request=request)
    assert error.request == request
    assert error.request.method == "POST"
    assert error.response is None


def test_response_keyword_is_kept_and_gives_its_request():
    request = prepared("http://example.com/missing")
    response = response_for(request)
    error = requests.HTTPError("404 Client Error", response=response)
    assert error.response == response
    assert error.response.status_code == 404
    assert error.request == request
    assert error.request.url == "http://example.com/missing"
    assert error.args == ("404 Client Error",)


def test_given_request_wins_over_the_request_of_the_response():
    of_response = prepared("http://example.com/first")
    given = prepared("http://example.com/second", method="POST")
    response = response_for(of_response)
    error = requests.HTTPError("conflict", request=given, response=response)
    assert error.request == given
    assert error.request.url == "http://example.com/second"
    assert error.request.method == "POST"
    assert error.response == response
    assert error.response.request.url == "http://example.com/first"


def test_request_none_with_response_takes_the_request_of_the_response():
    request = prepared("http://example.com/b")
    response = response_for(request, status=500)
    error = requests.exceptions.RetryError("gave up", request=None, response=response)
    assert error.request == request
    assert error.response.status_code == 500


def test_response_that_carries_no_request_leaves_request_none():
    response = requests.Response()
    error = requests.HTTPError("no request", response=response)
    assert error.response == response
    assert error.request is None


def test_response_object_without_request_attribute_leaves_request_none():
    error = requests.HTTPError("odd", response="not a response")
    assert error.response == "not a response"
    assert error.request is None


def test_keywords_alone_leave_no_arguments():
    request = prepared()
    error = requests.TooManyRedirects(request=request)
    assert error.args == ()
    assert str(error) == ""
    assert error.request == request
    assert error.response is None


def test_each_instance_keeps_its_own_request_and_response():
    first = requests.Timeout("first", request=prepared("http://example.com/1"))
    second = requests.Timeout("second")
    third = requests.Timeout("third", request=prepared("http://example.com/3"))
    assert first.request.url == "http://example.com/1"
    assert second.request is None
    assert third.request.url == "http://example.com/3"
    assert [first.response, second.response, third.response] == [None, None, None]


def test_errno_and_strerror_follow_the_io_error_base():
    error = requests.RequestException(2, "No such thing")
    assert error.errno == 2
    assert error.strerror == "No such thing"
    assert error.args == (2, "No such thing")
    assert str(error) == "[Errno 2] No such thing"
    single = requests.RequestException("only a message")
    assert single.errno is None
    assert single.strerror is None


def test_unknown_keyword_is_rejected():
    with pytest.raises(TypeError):
        requests.RequestException("message", status=500)
    with pytest.raises(TypeError):
        requests.HTTPError("message", request=prepared(), reason="x")


@pytest.mark.parametrize(
    "cls",
    [
        requests.exceptions.RequestException,
        requests.exceptions.InvalidJSONError,
        requests.exceptions.HTTPError,
        requests.exceptions.ConnectionError,
        requests.exceptions.ProxyError,
        requests.exceptions.SSLError,
        requests.exceptions.Timeout,
        requests.exceptions.ConnectTimeout,
        requests.exceptions.ReadTimeout,
        requests.URLRequired,
        requests.exceptions.TooManyRedirects,
        requests.exceptions.MissingSchema,
        requests.exceptions.InvalidSchema,
        requests.exceptions.InvalidURL,
        requests.exceptions.InvalidHeader,
        requests.exceptions.InvalidProxyURL,
        requests.exceptions.ChunkedEncodingError,
        requests.exceptions.ContentDecodingError,
        requests.exceptions.RetryError,
        requests.exceptions.UnrewindableBodyError,
    ],
    ids=lambda cls: cls.__name__,
)
def test_every_subclass_takes_request_and_response(cls):
    request = prepared("http://example.com/sub")
    response = response_for(request, status=502)
    error = cls("boom", response=response)
    assert error.args == ("boom",)
    assert str(error) == "boom"
    assert repr(error) == f"{cls.__name__}('boom')"
    assert error.response == response
    assert error.request == request
    bare = cls("bare")
    assert bare.request is None
    assert bare.response is None
    with_request = cls("with request", request=request)
    assert with_request.request == request
    assert with_request.response is None
