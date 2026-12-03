"""Sessions against the local httpbin server; stands for original tests."""

import contextlib

import pytest

import requests
from requests.adapters import HTTPAdapter
from requests.exceptions import ConnectionError, RetryError
from requests.models import urlencode


def test_fixes_1329(httpbin):
    """Ensure that header updates are done case-insensitively."""
    s = requests.Session()
    s.headers.update({"ACCEPT": "BOGUS"})
    s.headers.update({"accept": "application/json"})
    r = s.get(httpbin("get"))
    headers = r.request.headers
    assert headers["accept"] == "application/json"
    assert headers["Accept"] == "application/json"
    assert headers["ACCEPT"] == "application/json"


def test_header_remove_is_case_insensitive(httpbin):
    # From issue #1321
    s = requests.Session()
    s.headers["foo"] = "bar"
    r = s.get(httpbin("get"), headers={"FOO": None})
    assert "foo" not in r.request.headers


def test_params_are_merged_case_sensitive(httpbin):
    s = requests.Session()
    s.params["foo"] = "bar"
    r = s.get(httpbin("get"), params={"FOO": "bar"})
    assert r.json()["args"] == {"foo": "bar", "FOO": "bar"}


def test_manual_redirect_with_partial_body_read(httpbin):
    s = requests.Session()
    r1 = s.get(httpbin("redirect/2"), allow_redirects=False, stream=True)
    assert r1.is_redirect
    rg = s.resolve_redirects(r1, r1.request, stream=True)

    # read only the first eight bytes of the response body,
    # then follow the redirect
    r1.iter_content(8)
    r2 = next(rg)
    assert r2.is_redirect

    # read all of the response via iter_content,
    # then follow the redirect
    for _ in r2.iter_content():
        pass
    r3 = next(rg)
    assert not r3.is_redirect


class GzippedRedirectAdapter(HTTPAdapter):
    """Marks the first response it builds as gzipped, though its body is not."""

    def __init__(self):
        super().__init__()
        self.patched_responses = 0

    def build_response(self, *args, **kwargs):
        resp = super().build_response(*args, **kwargs)
        if not self.patched_responses:
            resp.raw.headers["content-encoding"] = "gzip"
        self.patched_responses += 1
        return resp


def test_redirect_with_wrong_gzipped_header(httpbin):
    # The original replaces build_response on the session's adapter; here an
    # adapter with the same build_response is mounted for the same URL.
    s = requests.Session()
    url = httpbin("redirect/1")
    adapter = GzippedRedirectAdapter()
    s.mount("http://", adapter)
    r = s.get(url)
    assert adapter.patched_responses == 2
    assert r.status_code == 200


def test_unconsumed_session_response_closes_connection(httpbin):
    s = requests.session()

    with contextlib.closing(s.get(httpbin("stream/4"), stream=True)) as response:
        pass

    assert response.raw.closed


def test_custom_redirect_mixin(httpbin):
    """Tests a custom mixin to overwrite ``get_redirect_target``.

    Ensures a subclassed ``requests.Session`` can handle a certain type of
    malformed redirect responses.

    1. original request receives a proper response: 302 redirect
    2. following the redirect, a malformed response is given:
        status code = HTTP 200
        location = alternate url
    3. the custom session catches the edge case and follows the redirect
    """
    url_final = httpbin("html")
    querystring_malformed = urlencode({"location": url_final})
    url_redirect_malformed = httpbin("response-headers?%s" % querystring_malformed)
    querystring_redirect = urlencode({"url": url_redirect_malformed})
    url_redirect = httpbin("redirect-to?%s" % querystring_redirect)
    urls_test = [
        url_redirect,
        url_redirect_malformed,
        url_final,
    ]

    class CustomRedirectSession(requests.Session):
        def get_redirect_target(self, resp):
            # default behavior
            if resp.is_redirect:
                return resp.headers["location"]
            # edge case - check to see if 'location' is in headers anyways
            location = resp.headers.get("location")
            if location and (location != resp.url):
                return location
            return None

    session = CustomRedirectSession()
    r = session.get(urls_test[0])
    assert len(r.history) == 2
    assert r.status_code == 200
    assert r.history[0].status_code == 302
    assert r.history[0].is_redirect
    assert r.history[1].status_code == 200
    assert not r.history[1].is_redirect
    assert r.url == urls_test[2]


def test_urllib3_retries(httpbin):
    from urllib3.util import Retry

    s = requests.Session()
    s.mount("http://", HTTPAdapter(max_retries=Retry(total=2, status_forcelist=[500])))

    with pytest.raises(RetryError):
        s.get(httpbin("status/500"))


def test_urllib3_pool_connection_closed(httpbin):
    s = requests.Session()
    s.mount("http://", HTTPAdapter(pool_connections=0, pool_maxsize=0))

    try:
        s.get(httpbin("status/200"))
    except ConnectionError as e:
        assert "Pool is closed." in str(e)
