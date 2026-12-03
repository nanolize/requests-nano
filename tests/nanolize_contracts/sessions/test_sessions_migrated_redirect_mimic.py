"""Original tests that mimic a redirect and run it through resolve_redirects."""

import io

import pytest

import requests
from requests.compat import cookielib, urljoin
from requests.cookies import cookiejar_from_dict

PROXY_VARS = ("http_proxy", "https_proxy", "no_proxy", "ftp_proxy", "all_proxy")


class RawBody(io.BytesIO):
    def release_conn(self, *args):
        return args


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


def test_header_and_body_removal_on_redirect(httpbin_url):
    purged_headers = ("Content-Length", "Content-Type")
    ses = requests.Session()
    req = requests.Request("POST", httpbin_url("post"), data={"test": "data"})
    prep = ses.prepare_request(req)
    resp = ses.send(prep)

    # Mimic a redirect response
    resp.status_code = 302
    resp.headers["location"] = "get"

    # Run request through resolve_redirects
    next_resp = next(ses.resolve_redirects(resp, prep))
    assert next_resp.request.body is None
    for header in purged_headers:
        assert header not in next_resp.request.headers


def test_transfer_enc_removal_on_redirect(httpbin_url):
    purged_headers = ("Transfer-Encoding", "Content-Type")
    ses = requests.Session()
    req = requests.Request("POST", httpbin_url("post"), data=(b"x" for x in range(1)))
    prep = ses.prepare_request(req)
    assert "Transfer-Encoding" in prep.headers

    # Create Response to avoid https://github.com/kevin1024/pytest-httpbin/issues/33
    resp = requests.Response()
    resp.raw = RawBody(b"the content")
    resp.request = prep

    # Mimic a redirect response
    resp.status_code = 302
    resp.headers["location"] = httpbin_url("get")

    # Run request through resolve_redirect
    next_resp = next(ses.resolve_redirects(resp, prep))
    assert next_resp.request.body is None
    for header in purged_headers:
        assert header not in next_resp.request.headers


def test_cookielib_cookiejar_on_redirect(httpbin_url):
    cj = cookiejar_from_dict({"foo": "bar"}, cookielib.CookieJar())
    s = requests.Session()
    s.cookies = cookiejar_from_dict({"cookie": "tasty"})

    # Prepare request without using Session
    req = requests.Request("GET", httpbin_url("headers"), cookies=cj)
    prep_req = req.prepare()

    # Send request and simulate redirect
    resp = s.send(prep_req)
    resp.status_code = 302
    resp.headers["location"] = httpbin_url("get")
    redirects = s.resolve_redirects(resp, prep_req)
    resp = next(redirects)

    # The redirected request carries the cookies of both jars
    cookies = {}
    for item in resp.request.headers["Cookie"].split("; "):
        name, _, value = item.partition("=")
        cookies[name] = value
    assert cookies["foo"] == "bar"
    assert cookies["cookie"] == "tasty"
