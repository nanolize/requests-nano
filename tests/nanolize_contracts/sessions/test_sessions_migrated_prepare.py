"""Original tests of session preparation and settings."""

import collections

import pytest

import requests
from requests.compat import urljoin

PROXY_VARS = ("http_proxy", "https_proxy", "no_proxy", "ftp_proxy", "all_proxy")
CA_VARS = ("REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE")


@pytest.fixture(autouse=True)
def clean_proxy_environ(monkeypatch):
    for var in PROXY_VARS:
        monkeypatch.delenv(var, raising=False)
        monkeypatch.delenv(var.upper(), raising=False)


@pytest.fixture
def httpbin_url(httpbin):
    base = getattr(httpbin, "url", None)
    if base is None:
        return httpbin
    base = base.rstrip("/") + "/"

    def inner(*suffix):
        return urljoin(base, "/".join(suffix))

    return inner


def test_params_original_order_is_preserved_by_default():
    param_ordered_dict = collections.OrderedDict(
        (("z", 1), ("a", 1), ("k", 1), ("d", 1))
    )
    session = requests.Session()
    request = requests.Request("GET", "http://example.com/", params=param_ordered_dict)
    prep = session.prepare_request(request)
    assert prep.url == "http://example.com/?z=1&a=1&k=1&d=1"


def test_headers_on_session_with_none_are_not_sent(httpbin_url):
    ses = requests.Session()
    ses.headers["Accept-Encoding"] = None
    req = requests.Request("GET", httpbin_url("get"))
    prep = ses.prepare_request(req)
    assert "Accept-Encoding" not in prep.headers


def test_headers_preserve_order(httpbin_url):
    ses = requests.Session()
    ses.headers = collections.OrderedDict()
    ses.headers["Accept-Encoding"] = "identity"
    ses.headers["First"] = "1"
    ses.headers["Second"] = "2"
    headers = collections.OrderedDict([("Third", "3"), ("Fourth", "4")])
    headers["Fifth"] = "5"
    headers["Second"] = "222"
    req = requests.Request("GET", httpbin_url("get"), headers=headers)
    prep = ses.prepare_request(req)
    items = list(prep.headers.items())
    assert items[0] == ("Accept-Encoding", "identity")
    assert items[1] == ("First", "1")
    assert items[2] == ("Second", "222")
    assert items[3] == ("Third", "3")
    assert items[4] == ("Fourth", "4")
    assert items[5] == ("Fifth", "5")


@pytest.mark.parametrize(
    "url,has_proxy_auth",
    (
        ("http://example.com", True),
        ("https://example.com", False),
    ),
)
def test_proxy_authorization_not_appended_to_https_request(url, has_proxy_auth):
    session = requests.Session()
    proxies = {
        "http": "http://test:pass@localhost:8080",
        "https": "http://test:pass@localhost:8090",
    }
    req = requests.Request("GET", url)
    prep = req.prepare()
    session.rebuild_proxies(prep, proxies)

    assert ("Proxy-Authorization" in prep.headers) is has_proxy_auth


@pytest.mark.parametrize(
    "env, expected",
    (
        ({}, True),
        ({"REQUESTS_CA_BUNDLE": "/some/path"}, "/some/path"),
        ({"REQUESTS_CA_BUNDLE": ""}, True),
        ({"CURL_CA_BUNDLE": "/some/path"}, "/some/path"),
        ({"CURL_CA_BUNDLE": ""}, True),
        ({"REQUESTS_CA_BUNDLE": "", "CURL_CA_BUNDLE": ""}, True),
        (
            {
                "REQUESTS_CA_BUNDLE": "/some/path",
                "CURL_CA_BUNDLE": "/curl/path",
            },
            "/some/path",
        ),
        (
            {
                "REQUESTS_CA_BUNDLE": "",
                "CURL_CA_BUNDLE": "/curl/path",
            },
            "/curl/path",
        ),
    ),
)
def test_env_cert_bundles(httpbin_url, monkeypatch, env, expected):
    s = requests.Session()
    for var in CA_VARS:
        monkeypatch.delenv(var, raising=False)
    for var, value in env.items():
        monkeypatch.setenv(var, value)
    settings = s.merge_environment_settings(
        url=httpbin_url("get"), proxies={}, stream=False, verify=True, cert=None
    )
    assert settings["verify"] == expected


def test_non_prepared_request_error():
    s = requests.Session()
    req = requests.Request("POST", "/")

    with pytest.raises(ValueError) as e:
        s.send(req)
    assert str(e.value) == "You can only send PreparedRequests."


def test_session_hooks_are_used_with_no_request_hooks(httpbin_url):
    def hook(*args, **kwargs):
        pass

    s = requests.Session()
    s.hooks["response"].append(hook)
    r = requests.Request("GET", httpbin_url())
    prep = s.prepare_request(r)
    assert prep.hooks["response"] != []
    assert prep.hooks["response"] == [hook]


def test_session_hooks_are_overridden_by_request_hooks(httpbin_url):
    def hook1(*args, **kwargs):
        pass

    def hook2(*args, **kwargs):
        pass

    assert hook1 is not hook2
    s = requests.Session()
    s.hooks["response"].append(hook2)
    r = requests.Request("GET", httpbin_url(), hooks={"response": [hook1]})
    prep = s.prepare_request(r)
    assert prep.hooks["response"] == [hook1]


def test_prepare_request_with_bytestring_url():
    req = requests.Request("GET", b"https://httpbin.org/")
    s = requests.Session()
    prep = s.prepare_request(req)
    assert prep.url == "https://httpbin.org/"


def test_cannot_send_unprepared_requests(httpbin_url):
    r = requests.Request(url=httpbin_url())
    with pytest.raises(ValueError):
        requests.Session().send(r)
