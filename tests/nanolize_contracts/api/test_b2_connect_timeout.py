"""Tests of the one-shot request functions, taken over from tests/test_requests.py.

The connect timeout of requests.get, with an address where nothing answers.
"""

import pytest
from urllib3.util import Timeout as Urllib3Timeout

import requests
from requests.exceptions import ConnectionError, ConnectTimeout, Timeout

# Requests to this URL should always fail with a connection timeout (nothing
# listening on that port)
TARPIT = "http://10.255.255.1"


@pytest.fixture(autouse=True)
def clean_proxy_environ(monkeypatch):
    """Remove proxy related environment variables for every test."""
    proxy_vars = ("http_proxy", "https_proxy", "no_proxy", "ftp_proxy", "all_proxy")
    for var in proxy_vars:
        monkeypatch.delenv(var, raising=False)
        monkeypatch.delenv(var.upper(), raising=False)


@pytest.mark.parametrize(
    "timeout", ((0.1, None), Urllib3Timeout(connect=0.1, read=None))
)
def test_connect_timeout(timeout):
    try:
        requests.get(TARPIT, timeout=timeout)
        pytest.fail("The connect() request should time out.")
    except ConnectTimeout as e:
        assert isinstance(e, ConnectionError)
        assert isinstance(e, Timeout)


@pytest.mark.parametrize("timeout", ((0.1, 0.1), Urllib3Timeout(connect=0.1, read=0.1)))
def test_total_timeout_connect(timeout):
    try:
        requests.get(TARPIT, timeout=timeout)
        pytest.fail("The connect() request should time out.")
    except ConnectTimeout:
        pass
