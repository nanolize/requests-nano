"""HTTPAdapter.send through a connection pool that a subclass hands out.

``get_connection_with_tls_context`` is the hook a subclass overrides to choose
the connection pool. The pool of these tests records the request it is asked
to make and answers with a prepared outcome, so no connection is opened.
"""

import io

import pytest
import urllib3
from urllib3 import exceptions as transport
from urllib3.util import Timeout
from urllib3.util.retry import Retry

import requests
from requests.adapters import HTTPAdapter
from requests.exceptions import (
    ConnectionError,
    ConnectTimeout,
    InvalidHeader,
    ProxyError,
    ReadTimeout,
    RetryError,
    SSLError,
)

URL = "http://transport.invalid/path?q=1"


def prepared(url=URL, method="GET", **kwargs):
    return requests.Request(method, url, **kwargs).prepare()


def raw_response(body=b"payload", status=200, reason="OK"):
    return urllib3.HTTPResponse(
        body=io.BytesIO(body),
        headers={"Content-Type": "text/plain; charset=utf-8", "X-Served": "yes"},
        status=status,
        reason=reason,
        preload_content=False,
    )


def stub_adapter(outcome, **adapter_kwargs):
    """An adapter whose pool records each request and gives ``outcome``."""
    calls = []

    class RecordingPool(urllib3.HTTPConnectionPool):
        def urlopen(
            self,
            method,
            url,
            body=None,
            headers=None,
            retries=None,
            redirect=True,
            assert_same_host=True,
            timeout=None,
            pool_timeout=None,
            release_conn=None,
            chunked=False,
            body_pos=None,
            preload_content=True,
            decode_content=True,
            **response_kw,
        ):
            calls.append(
                {
                    "method": method,
                    "url": url,
                    "body": body,
                    "headers": dict(headers),
                    "retries": retries,
                    "redirect": redirect,
                    "timeout": timeout,
                    "chunked": chunked,
                }
            )
            if isinstance(outcome, BaseException):
                raise outcome
            return outcome

    pool = RecordingPool("transport.invalid", 80)

    class StubAdapter(HTTPAdapter):
        def get_connection_with_tls_context(
            self, request, verify, proxies=None, cert=None
        ):
            return pool

    return StubAdapter(**adapter_kwargs), pool, calls


def test_send_returns_the_response_built_from_the_transport_response():
    adapter, pool, calls = stub_adapter(raw_response(status=202, reason="Accepted"))
    request = prepared(headers={"X-Client": "abc"})

    response = adapter.send(request)

    assert isinstance(response, requests.Response)
    assert response.status_code == 202
    assert response.reason == "Accepted"
    assert response.url == URL
    assert response.headers["x-served"] == "yes"
    assert response.encoding == "utf-8"
    assert response.request.url == URL
    assert response.connection == adapter
    assert response.content == b"payload"
    assert response.text == "payload"

    assert len(calls) == 1
    assert calls[0]["method"] == "GET"
    assert calls[0]["url"] == "/path?q=1"
    assert calls[0]["body"] is None
    assert calls[0]["headers"] == {"X-Client": "abc"}
    assert calls[0]["chunked"] is False
    # redirects are left to the caller
    assert calls[0]["redirect"] is False


def test_send_leaves_the_body_unread_for_streaming():
    adapter, pool, calls = stub_adapter(raw_response(body=b"abcdef"))
    response = adapter.send(prepared(), stream=True)
    assert response.raw.read(3) == b"abc"
    assert b"".join(response.iter_content(2)) == b"def"


def test_send_passes_a_body_with_a_known_length_unchunked():
    adapter, pool, calls = stub_adapter(raw_response())
    adapter.send(prepared(method="POST", data=b"abc"))
    assert calls[0]["method"] == "POST"
    assert calls[0]["body"] == b"abc"
    assert calls[0]["headers"]["Content-Length"] == "3"
    assert calls[0]["chunked"] is False


def test_send_passes_a_body_without_length_chunked():
    def parts():
        yield b"a"
        yield b"b"

    adapter, pool, calls = stub_adapter(raw_response())
    adapter.send(prepared(method="POST", data=parts()))
    assert "Content-Length" not in calls[0]["headers"]
    assert calls[0]["chunked"] is True
    assert b"".join(calls[0]["body"]) == b"ab"


@pytest.mark.parametrize(
    "timeout, connect, read",
    [
        (None, None, None),
        (5, 5, 5),
        (2.5, 2.5, 2.5),
        ((3, 4), 3, 4),
        ((3, None), 3, None),
        ((None, 4), None, 4),
        (Timeout(connect=6, read=7), 6, 7),
    ],
)
def test_send_turns_the_timeout_into_connect_and_read_timeouts(timeout, connect, read):
    adapter, pool, calls = stub_adapter(raw_response())
    adapter.send(prepared(), timeout=timeout)
    used = calls[0]["timeout"]
    assert isinstance(used, Timeout)
    assert used.connect_timeout == connect
    assert used.read_timeout == read


def test_send_refuses_a_malformed_timeout_before_it_asks_the_pool():
    adapter, pool, calls = stub_adapter(raw_response())
    with pytest.raises(ValueError) as excinfo:
        adapter.send(prepared(), timeout=(1, 2, 3))
    assert str(excinfo.value) == (
        "Invalid timeout (1, 2, 3). Pass a (connect, read) timeout tuple, "
        "or a single float to set both timeouts to the same value."
    )
    assert calls == []


def test_send_uses_the_retries_of_the_adapter():
    adapter, pool, calls = stub_adapter(raw_response())
    adapter.send(prepared())
    assert isinstance(calls[0]["retries"], Retry)
    assert calls[0]["retries"].total == 0
    assert calls[0]["retries"].read is False

    configured = Retry(total=4, backoff_factor=0.25)
    adapter, pool, calls = stub_adapter(raw_response(), max_retries=configured)
    adapter.send(prepared())
    assert calls[0]["retries"].total == 4
    assert calls[0]["retries"].backoff_factor == 0.25


def test_send_requests_the_full_url_through_an_http_proxy_only():
    proxies = {"http": "http://proxy.invalid:3128"}
    adapter, pool, calls = stub_adapter(raw_response())
    adapter.send(prepared("http://u:p@transport.invalid/a?b=1#c"), proxies=proxies)
    assert calls[0]["url"] == "http://transport.invalid/a?b=1"

    socks = {"http": "socks5://proxy.invalid:1080"}
    adapter, pool, calls = stub_adapter(raw_response())
    adapter.send(prepared("http://transport.invalid/a?b=1#c"), proxies=socks)
    assert calls[0]["url"] == "/a?b=1"


def test_send_sends_the_headers_that_add_headers_put_on_the_request():
    calls = []

    class Pool(urllib3.HTTPConnectionPool):
        def urlopen(self, method, url, **kwargs):
            calls.append(dict(kwargs["headers"]))
            return raw_response()

    pool = Pool("transport.invalid", 80)

    class Adding(HTTPAdapter):
        def get_connection_with_tls_context(
            self, request, verify, proxies=None, cert=None
        ):
            return pool

        def add_headers(self, request, **kwargs):
            request.headers["X-Timeout"] = str(kwargs["timeout"])

    response = Adding().send(prepared(headers={"X-Client": "abc"}), timeout=9)
    assert calls == [{"X-Client": "abc", "X-Timeout": "9"}]
    assert response.status_code == 200


def max_retry_error(reason):
    pool = urllib3.HTTPConnectionPool("transport.invalid", 80)
    return transport.MaxRetryError(pool, "/path?q=1", reason)


def pool_error(kind):
    pool = urllib3.HTTPConnectionPool("transport.invalid", 80)
    return kind(pool, "/path?q=1", "the pool failed")


@pytest.mark.parametrize(
    "outcome, expected",
    [
        (transport.ProtocolError("connection aborted"), ConnectionError),
        (OSError("socket failure"), ConnectionError),
        (
            max_retry_error(transport.ConnectTimeoutError("timed out")),
            ConnectTimeout,
        ),
        (max_retry_error(transport.ResponseError("too many 503s")), RetryError),
        (
            max_retry_error(transport.ProxyError("no proxy", OSError("refused"))),
            ProxyError,
        ),
        (max_retry_error(transport.SSLError("bad certificate")), SSLError),
        (max_retry_error(transport.ProtocolError("aborted")), ConnectionError),
        (max_retry_error(None), ConnectionError),
        (transport.SSLError("bad certificate"), SSLError),
        (pool_error(transport.ReadTimeoutError), ReadTimeout),
        (transport.InvalidHeader("bad header"), InvalidHeader),
    ],
)
def test_send_translates_transport_errors(outcome, expected):
    adapter, pool, calls = stub_adapter(outcome)
    request = prepared()
    with pytest.raises(expected) as excinfo:
        adapter.send(request)
    error = excinfo.value
    assert isinstance(error, requests.RequestException)
    assert error.request.url == URL
    assert error.response is None
    # the transport's error is kept as the argument of the library's
    assert error.args == (outcome,)
    assert len(calls) == 1


@pytest.mark.parametrize(
    "outcome",
    [
        transport.ProtocolError("connection aborted"),
        max_retry_error(transport.ProtocolError("aborted")),
        max_retry_error(None),
    ],
)
def test_send_plain_connection_errors_are_no_more_specific_error(outcome):
    adapter, pool, calls = stub_adapter(outcome)
    with pytest.raises(ConnectionError) as excinfo:
        adapter.send(prepared())
    specific = (ConnectTimeout, ProxyError, SSLError, RetryError, ReadTimeout)
    assert not isinstance(excinfo.value, specific)


def test_send_translates_a_closed_pool_into_a_connection_error():
    pool = urllib3.HTTPConnectionPool("transport.invalid", 80)
    outcome = transport.ClosedPoolError(pool, "Pool is closed.")
    adapter, pool, calls = stub_adapter(outcome)
    with pytest.raises(ConnectionError) as excinfo:
        adapter.send(prepared())
    assert excinfo.value.request.url == URL
    assert excinfo.value.args == (outcome,)


def test_send_translates_a_proxy_error_of_the_transport():
    outcome = transport.ProxyError("no proxy", OSError("refused"))
    adapter, pool, calls = stub_adapter(outcome)
    with pytest.raises(ProxyError) as excinfo:
        adapter.send(prepared())
    assert isinstance(excinfo.value, ConnectionError)
    assert excinfo.value.args == (outcome,)


def test_send_lets_other_transport_errors_through_unchanged():
    outcome = transport.DecodeError("cannot decode")
    adapter, pool, calls = stub_adapter(outcome)
    with pytest.raises(transport.DecodeError) as excinfo:
        adapter.send(prepared())
    assert not isinstance(excinfo.value, requests.RequestException)
    assert str(excinfo.value) == "cannot decode"


def test_send_after_a_failure_uses_the_pool_again():
    adapter, pool, calls = stub_adapter(transport.ProtocolError("aborted"))
    for attempt in (1, 2):
        with pytest.raises(ConnectionError):
            adapter.send(prepared())
        assert len(calls) == attempt
