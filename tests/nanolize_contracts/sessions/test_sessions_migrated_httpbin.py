"""Original tests that send through a session to the local httpbin server."""

import pickle

import pytest

import requests
from requests.auth import HTTPDigestAuth
from requests.compat import builtin_str, cookielib, getproxies, urljoin, urlparse
from requests.cookies import cookiejar_from_dict
from requests.hooks import default_hooks

PROXY_VARS = ("http_proxy", "https_proxy", "no_proxy", "ftp_proxy", "all_proxy")
DIGEST_AUTH_ALGO = ("MD5", "SHA-256", "SHA-512")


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


@pytest.mark.parametrize("scheme", ("http://", "HTTP://", "hTTp://", "HttP://"))
def test_mixed_case_scheme_acceptable(httpbin_url, scheme):
    s = requests.Session()
    s.proxies = getproxies()
    parts = urlparse(httpbin_url("get"))
    url = scheme + parts.netloc + parts.path
    r = requests.Request("GET", url)
    r = s.send(r.prepare())
    assert r.status_code == 200, f"failed for scheme {scheme}"


def test_http_200_ok_get_alternative(httpbin_url):
    r = requests.Request("GET", httpbin_url("get"))
    s = requests.Session()
    s.proxies = getproxies()

    r = s.send(r.prepare())

    assert r.status_code == 200


def test_http_302_too_many_redirects_with_params(httpbin_url):
    s = requests.session()
    s.max_redirects = 5
    try:
        s.get(httpbin_url("relative-redirect", "50"))
    except requests.TooManyRedirects as e:
        url = httpbin_url("relative-redirect", "45")
        assert e.request.url == url
        assert e.response.url == url
        assert len(e.response.history) == 5
    else:
        pytest.fail(
            "Expected custom max number of redirects to be respected but was not"
        )


def test_set_cookie_on_301(httpbin_url):
    s = requests.session()
    url = httpbin_url("cookies/set?foo=bar")
    s.get(url)
    assert s.cookies["foo"] == "bar"


def test_cookie_sent_on_redirect(httpbin_url):
    s = requests.session()
    s.get(httpbin_url("cookies/set?foo=bar"))
    r = s.get(httpbin_url("redirect/1"))  # redirects to httpbin('get')
    assert "Cookie" in r.json()["headers"]


def test_cookie_removed_on_expire(httpbin_url):
    s = requests.session()
    s.get(httpbin_url("cookies/set?foo=bar"))
    assert s.cookies["foo"] == "bar"
    s.get(
        httpbin_url("response-headers"),
        params={"Set-Cookie": "foo=deleted; expires=Thu, 01-Jan-1970 00:00:01 GMT"},
    )
    assert "foo" not in s.cookies


def test_cookie_quote_wrapped(httpbin_url):
    s = requests.session()
    s.get(httpbin_url('cookies/set?foo="bar:baz"'))
    assert s.cookies["foo"] == '"bar:baz"'


def test_cookie_persists_via_api(httpbin_url):
    s = requests.session()
    r = s.get(httpbin_url("redirect/1"), cookies={"foo": "bar"})
    assert "foo" in r.request.headers["Cookie"]
    assert "foo" in r.history[0].request.headers["Cookie"]


def test_request_cookie_overrides_session_cookie(httpbin_url):
    s = requests.session()
    s.cookies["foo"] = "bar"
    r = s.get(httpbin_url("cookies"), cookies={"foo": "baz"})
    assert r.json()["cookies"]["foo"] == "baz"
    # Session cookie should not be modified
    assert s.cookies["foo"] == "bar"


def test_request_cookies_not_persisted(httpbin_url):
    s = requests.session()
    s.get(httpbin_url("cookies"), cookies={"foo": "baz"})
    # Sending a request with cookies should not add cookies to the session
    assert not s.cookies


def test_generic_cookiejar_works(httpbin_url):
    cj = cookielib.CookieJar()
    cookiejar_from_dict({"foo": "bar"}, cj)
    s = requests.session()
    s.cookies = cj
    r = s.get(httpbin_url("cookies"))
    # Make sure the cookie was sent
    assert r.json()["cookies"]["foo"] == "bar"
    # Make sure the session cj is still the custom one
    assert s.cookies is cj


def test_param_cookiejar_works(httpbin_url):
    cj = cookielib.CookieJar()
    cookiejar_from_dict({"foo": "bar"}, cj)
    s = requests.session()
    r = s.get(httpbin_url("cookies"), cookies=cj)
    # Make sure the cookie was sent
    assert r.json()["cookies"]["foo"] == "bar"


def test_proxy_authorization_preserved_on_request(httpbin_url):
    proxy_auth_value = "Bearer XXX"
    session = requests.Session()
    session.headers.update({"Proxy-Authorization": proxy_auth_value})
    resp = session.request(method="GET", url=httpbin_url("get"))
    sent_headers = resp.json().get("headers", {})

    assert sent_headers.get("Proxy-Authorization") == proxy_auth_value


def test_digest_auth_sets_session_cookies(httpbin_url):
    for authtype in DIGEST_AUTH_ALGO:
        url = httpbin_url("digest-auth", "auth", "user", "pass", authtype)
        auth = HTTPDigestAuth("user", "pass")
        s = requests.Session()
        s.get(url, auth=auth)
        assert s.cookies["fake"] == "fake_value"


def test_unicode_method_name_with_request_object(httpbin_url):
    s = requests.Session()
    with open(__file__, "rb") as f:
        files = {"file": f}
        req = requests.Request("POST", httpbin_url("post"), files=files)
        prep = s.prepare_request(req)
    assert isinstance(prep.method, builtin_str)
    assert prep.method == "POST"

    resp = s.send(prep)
    assert resp.status_code == 200


def test_hook_receives_request_arguments(httpbin_url):
    def hook(resp, **kwargs):
        assert resp is not None
        assert kwargs != {}

    s = requests.Session()
    r = requests.Request("GET", httpbin_url(), hooks={"response": hook})
    prep = s.prepare_request(r)
    s.send(prep)


def test_prepared_request_hook(httpbin_url):
    def hook(resp, **kwargs):
        resp.hook_working = True
        return resp

    req = requests.Request("GET", httpbin_url(), hooks={"response": hook})
    prep = req.prepare()

    s = requests.Session()
    s.proxies = getproxies()
    resp = s.send(prep)

    assert hasattr(resp, "hook_working")


def test_prepared_from_session(httpbin_url):
    class DummyAuth(requests.auth.AuthBase):
        def __call__(self, r):
            r.headers["Dummy-Auth-Test"] = "dummy-auth-test-ok"
            return r

    req = requests.Request("GET", httpbin_url("headers"))
    assert not req.auth

    s = requests.Session()
    s.auth = DummyAuth()

    prep = s.prepare_request(req)
    resp = s.send(prep)

    assert resp.json()["headers"]["Dummy-Auth-Test"] == "dummy-auth-test-ok"


def test_request_with_bytestring_host(httpbin_url):
    s = requests.Session()
    resp = s.request(
        "GET",
        httpbin_url("cookies/set?cookie=value"),
        allow_redirects=False,
        headers={"Host": b"httpbin.org"},
    )
    assert resp.cookies.get("cookie") == "value"


def test_prepared_request_is_pickleable(httpbin_url):
    p = requests.Request("GET", httpbin_url("get")).prepare()

    # Verify PreparedRequest can be pickled and unpickled
    r = pickle.loads(pickle.dumps(p))
    assert r.url == p.url
    assert r.headers == p.headers
    assert r.body == p.body

    # Verify unpickled PreparedRequest sends properly
    s = requests.Session()
    resp = s.send(r)
    assert resp.status_code == 200


def test_prepared_request_with_file_is_pickleable(httpbin_url):
    with open(__file__, "rb") as f:
        r = requests.Request("POST", httpbin_url("post"), files={"file": f})
        p = r.prepare()

    # Verify PreparedRequest can be pickled and unpickled
    r = pickle.loads(pickle.dumps(p))
    assert r.url == p.url
    assert r.headers == p.headers
    assert r.body == p.body

    # Verify unpickled PreparedRequest sends properly
    s = requests.Session()
    resp = s.send(r)
    assert resp.status_code == 200


def test_prepared_request_with_hook_is_pickleable(httpbin_url):
    r = requests.Request("GET", httpbin_url("get"), hooks=default_hooks())
    p = r.prepare()

    # Verify PreparedRequest can be pickled
    r = pickle.loads(pickle.dumps(p))
    assert r.url == p.url
    assert r.headers == p.headers
    assert r.body == p.body
    assert r.hooks == p.hooks

    # Verify unpickled PreparedRequest sends properly
    s = requests.Session()
    resp = s.send(r)
    assert resp.status_code == 200
