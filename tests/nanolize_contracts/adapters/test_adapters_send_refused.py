"""HTTPAdapter.send against a loopback port where nothing listens."""

import pytest
from urllib3.util import Timeout
from urllib3.util.retry import Retry

import requests
from requests.adapters import HTTPAdapter
from requests.exceptions import (
    ConnectionError,
    ConnectTimeout,
    ProxyError,
    SSLError,
)

URL = "http://127.0.0.1:1/x"
SECURE_URL = "https://127.0.0.1:1/x"


def prepared(url, **kwargs):
    return requests.Request("GET", url, **kwargs).prepare()


def assert_plain_connection_error(error, url):
    assert isinstance(error, ConnectionError)
    assert isinstance(error, requests.RequestException)
    assert not isinstance(error, (ConnectTimeout, ProxyError, SSLError))
    assert error.request.url == url
    assert error.request.method == "GET"
    assert error.response is None


@pytest.mark.parametrize("url", [URL, SECURE_URL])
def test_refused_connection_is_a_connection_error_with_the_request(url):
    with pytest.raises(ConnectionError) as excinfo:
        HTTPAdapter().send(prepared(url), verify=False)
    assert_plain_connection_error(excinfo.value, url)


@pytest.mark.parametrize(
    "timeout",
    [None, 5, 2.5, (3, 4), (3, None), (None, 4), Timeout(connect=3, read=4)],
)
def test_refused_connection_with_every_accepted_form_of_timeout(timeout):
    with pytest.raises(ConnectionError) as excinfo:
        HTTPAdapter().send(prepared(URL), timeout=timeout)
    assert_plain_connection_error(excinfo.value, URL)


@pytest.mark.parametrize(
    "max_retries",
    [1, 2, Retry(total=2, backoff_factor=0), Retry(connect=1, backoff_factor=0)],
)
def test_refused_connection_after_the_retries_are_used_up(max_retries):
    adapter = HTTPAdapter(max_retries=max_retries)
    with pytest.raises(ConnectionError) as excinfo:
        adapter.send(prepared(URL))
    assert_plain_connection_error(excinfo.value, URL)


@pytest.mark.parametrize(
    "url, proxies",
    [
        (URL, {"http": "http://127.0.0.1:1"}),
        (URL, {"all": "127.0.0.1:1"}),
        (SECURE_URL, {"https": "http://127.0.0.1:1"}),
    ],
)
def test_refused_proxy_is_a_proxy_error(url, proxies):
    with pytest.raises(ProxyError) as excinfo:
        HTTPAdapter().send(prepared(url), verify=False, proxies=proxies)
    assert isinstance(excinfo.value, ConnectionError)
    assert excinfo.value.request.url == url


def test_proxy_of_another_scheme_is_not_used():
    with pytest.raises(ConnectionError) as excinfo:
        HTTPAdapter().send(prepared(URL), proxies={"https": "http://127.0.0.1:1"})
    assert_plain_connection_error(excinfo.value, URL)


def test_send_again_after_a_failure_and_after_close():
    adapter = HTTPAdapter()
    request = prepared(URL)
    with pytest.raises(ConnectionError) as first:
        adapter.send(request)
    with pytest.raises(ConnectionError) as second:
        adapter.send(request)
    adapter.close()
    with pytest.raises(ConnectionError) as third:
        adapter.send(request)
    for excinfo in (first, second, third):
        assert_plain_connection_error(excinfo.value, URL)


def test_send_hands_its_arguments_to_add_headers_before_it_connects():
    seen = []

    class Recording(HTTPAdapter):
        def add_headers(self, request, **kwargs):
            seen.append((request.url, kwargs))

    proxies = {"https": "http://127.0.0.1:1"}
    with pytest.raises(ConnectionError):
        Recording().send(
            prepared(URL),
            stream=True,
            timeout=(3, 4),
            verify=False,
            cert=None,
            proxies=proxies,
        )
    assert seen == [
        (
            URL,
            {
                "stream": True,
                "timeout": (3, 4),
                "verify": False,
                "cert": None,
                "proxies": {"https": "http://127.0.0.1:1"},
            },
        )
    ]

    # the defaults of send
    with pytest.raises(ConnectionError):
        Recording().send(prepared(URL))
    assert seen[1:] == [
        (
            URL,
            {
                "stream": False,
                "timeout": None,
                "verify": True,
                "cert": None,
                "proxies": None,
            },
        )
    ]
