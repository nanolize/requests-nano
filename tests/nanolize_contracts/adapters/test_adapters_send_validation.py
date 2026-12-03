"""HTTPAdapter.send: what it refuses before anything is sent."""

import pytest

import requests
from requests.adapters import HTTPAdapter
from requests.exceptions import InvalidProxyURL, InvalidURL

# Nothing listens on this loopback port: a send that got past its checks
# would end with another error than the one a test expects.
URL = "http://127.0.0.1:1/x"
SECURE_URL = "https://127.0.0.1:1/x"


def prepared(url):
    return requests.Request("GET", url).prepare()


@pytest.mark.parametrize(
    "timeout, shown",
    [
        ((1, 2, 3), "(1, 2, 3)"),
        ((1,), "(1,)"),
        ((), "()"),
        (("a", "b"), "('a', 'b')"),
    ],
)
def test_send_refuses_a_timeout_tuple_that_is_not_connect_and_read(timeout, shown):
    with pytest.raises(ValueError) as excinfo:
        HTTPAdapter().send(prepared(URL), timeout=timeout)
    assert str(excinfo.value) == (
        f"Invalid timeout {shown}. Pass a (connect, read) timeout tuple, "
        "or a single float to set both timeouts to the same value."
    )
    assert not isinstance(excinfo.value, requests.RequestException)


@pytest.mark.parametrize("timeout", ["foo", 0, -1])
def test_send_refuses_a_timeout_that_is_no_positive_number(timeout):
    with pytest.raises(ValueError) as excinfo:
        HTTPAdapter().send(prepared(URL), timeout=timeout)
    assert not isinstance(excinfo.value, requests.RequestException)


def test_send_refuses_a_ca_bundle_that_does_not_exist(tmp_path):
    missing = str(tmp_path / "missing-ca.pem")
    with pytest.raises(OSError) as excinfo:
        HTTPAdapter().send(prepared(SECURE_URL), verify=missing)
    assert str(excinfo.value) == (
        f"Could not find a suitable TLS CA certificate bundle, invalid path: {missing}"
    )
    assert not isinstance(excinfo.value, requests.RequestException)


def test_send_refuses_a_client_certificate_that_does_not_exist(tmp_path):
    missing = str(tmp_path / "missing.crt")
    with pytest.raises(OSError) as excinfo:
        HTTPAdapter().send(prepared(SECURE_URL), verify=False, cert=missing)
    assert str(excinfo.value) == (
        f"Could not find the TLS certificate file, invalid path: {missing}"
    )


def test_send_refuses_a_client_key_that_does_not_exist(tmp_path):
    cert = tmp_path / "client.crt"
    cert.write_text("", encoding="utf-8")
    missing = str(tmp_path / "missing.key")
    with pytest.raises(OSError) as excinfo:
        HTTPAdapter().send(
            prepared(SECURE_URL), verify=False, cert=(str(cert), missing)
        )
    assert str(excinfo.value) == (
        f"Could not find the TLS key file, invalid path: {missing}"
    )


@pytest.mark.parametrize("proxy", ["http://", "http://:3128"])
def test_send_refuses_a_proxy_url_without_host(proxy):
    adapter = HTTPAdapter()
    with pytest.raises(InvalidProxyURL) as excinfo:
        adapter.send(prepared(URL), proxies={"http": proxy})
    assert str(excinfo.value) == (
        "Please check proxy URL. It is malformed and could be missing the host."
    )
    assert adapter.proxy_manager == {}


def test_send_refuses_a_url_with_a_port_out_of_range():
    request = prepared("ws://example.com:99999999/x")
    with pytest.raises(InvalidURL) as excinfo:
        HTTPAdapter().send(request)
    assert excinfo.value.request.url == "ws://example.com:99999999/x"


def test_send_refuses_a_url_without_host():
    request = prepared("foo:bar")
    with pytest.raises(InvalidURL) as excinfo:
        HTTPAdapter().send(request)
    assert excinfo.value.request.url == "foo:bar"
    assert excinfo.value.response is None
