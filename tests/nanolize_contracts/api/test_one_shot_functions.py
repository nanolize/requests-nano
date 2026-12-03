"""The one-shot request functions of the requests package, against a local httpbin server."""

import pytest

import requests
from requests.compat import urljoin
from requests.exceptions import (
    ConnectionError,
    InvalidSchema,
    InvalidURL,
    MissingSchema,
    ProxyError,
)


@pytest.fixture(autouse=True)
def clean_proxy_environ(monkeypatch):
    """Remove proxy related environment variables for every test."""
    proxy_vars = ("http_proxy", "https_proxy", "no_proxy", "ftp_proxy", "all_proxy")
    for var in proxy_vars:
        monkeypatch.delenv(var, raising=False)
        monkeypatch.delenv(var.upper(), raising=False)


@pytest.fixture
def httpbin_url(httpbin):
    """URL builder for the local httpbin server, with or without the repository's conftest."""
    base = getattr(httpbin, "url", None)
    if base is None:
        base = httpbin()
    base = base.rstrip("/") + "/"

    def inner(*suffix):
        return urljoin(base, "/".join(suffix))

    return inner


@pytest.mark.parametrize(
    "name, method",
    (
        ("get", "GET"),
        ("post", "POST"),
        ("put", "PUT"),
        ("patch", "PATCH"),
        ("delete", "DELETE"),
    ),
)
def test_function_sends_its_method(httpbin_url, name, method):
    functions = {
        "get": requests.get,
        "post": requests.post,
        "put": requests.put,
        "patch": requests.patch,
        "delete": requests.delete,
    }
    url = httpbin_url("anything")
    r = functions[name](url)
    assert isinstance(r, requests.Response)
    assert r.status_code == 200
    assert r.url == url
    assert r.request.method == method
    echoed = r.json()
    assert echoed["method"] == method
    assert echoed["args"] == {}
    assert echoed["data"] == ""
    assert echoed["form"] == {}
    assert echoed["json"] is None


def test_head_sends_head_and_gets_no_body(httpbin_url):
    r = requests.head(httpbin_url("anything"))
    assert isinstance(r, requests.Response)
    assert r.status_code == 200
    assert r.request.method == "HEAD"
    assert r.content == b""
    assert r.headers["Content-Type"] == "application/json"


def test_options_sends_options(httpbin_url):
    r = requests.options(httpbin_url("anything"))
    assert isinstance(r, requests.Response)
    assert r.status_code == 200
    assert r.request.method == "OPTIONS"
    assert r.content == b""
    allowed = [m.strip() for m in r.headers["Allow"].split(",")]
    assert "OPTIONS" in allowed


@pytest.mark.parametrize("method", ("POST", "post", "pOsT"))
def test_request_takes_the_method_in_any_case(httpbin_url, method):
    r = requests.request(method, httpbin_url("anything"), data=b"abc")
    assert r.status_code == 200
    assert r.request.method == "POST"
    echoed = r.json()
    assert echoed["method"] == "POST"
    assert echoed["data"] == "abc"


def test_request_passes_keyword_arguments_on(httpbin_url):
    r = requests.request(
        "DELETE",
        httpbin_url("delete"),
        params={"p": "q"},
        data={"x": "1"},
        headers={"X-Probe": "one-shot"},
    )
    assert r.status_code == 200
    assert r.url == httpbin_url("delete") + "?p=q"
    echoed = r.json()
    assert echoed["args"] == {"p": "q"}
    assert echoed["form"] == {"x": "1"}
    assert echoed["headers"]["X-Probe"] == "one-shot"


def test_request_with_unknown_method_is_sent_as_given(httpbin_url):
    # httpbin answers a method it has no route for with 405.
    r = requests.request("bogus", httpbin_url("get"))
    assert r.request.method == "BOGUS"
    assert r.status_code == 405


def test_get_takes_params_as_second_positional_argument(httpbin_url):
    url = httpbin_url("get")
    r = requests.get(url, {"a": "1", "b": ["x", "y"]})
    assert r.status_code == 200
    assert r.url == url + "?a=1&b=x&b=y"
    assert r.json()["args"] == {"a": "1", "b": ["x", "y"]}


def test_get_params_keyword_none_and_empty(httpbin_url):
    url = httpbin_url("get")

    r = requests.get(url, params={"q": "test"})
    assert r.url == url + "?q=test"
    assert r.json()["args"] == {"q": "test"}

    r = requests.get(url, params=None)
    assert r.url == url
    assert r.json()["args"] == {}

    r = requests.get(url, params={})
    assert r.url == url
    assert r.json()["args"] == {}

    r = requests.get(url)
    assert r.url == url
    assert r.json()["args"] == {}


def test_post_takes_data_then_json_positionally(httpbin_url):
    url = httpbin_url("post")

    r = requests.post(url, {"a": "b"})
    echoed = r.json()
    assert echoed["form"] == {"a": "b"}
    assert echoed["json"] is None
    assert echoed["headers"]["Content-Type"] == "application/x-www-form-urlencoded"

    r = requests.post(url, None, {"k": [1, 2]})
    echoed = r.json()
    assert echoed["form"] == {}
    assert echoed["data"] == '{"k": [1, 2]}'
    assert echoed["json"] == {"k": [1, 2]}
    assert echoed["headers"]["Content-Type"] == "application/json"


def test_post_keywords_data_and_json(httpbin_url):
    url = httpbin_url("post")

    r = requests.post(url, json={"k": "v"})
    assert r.json()["json"] == {"k": "v"}
    assert r.request.body == b'{"k": "v"}'

    r = requests.post(url, data="raw text")
    echoed = r.json()
    assert echoed["data"] == "raw text"
    assert echoed["json"] is None

    # With both, the data is the body and the json is not sent.
    r = requests.post(url, data={"a": "b"}, json={"k": "v"})
    echoed = r.json()
    assert echoed["form"] == {"a": "b"}
    assert echoed["json"] is None

    # Without either, the body is empty.
    r = requests.post(url)
    echoed = r.json()
    assert echoed["data"] == ""
    assert echoed["form"] == {}
    assert echoed["headers"]["Content-Length"] == "0"


def test_put_takes_data_as_second_positional_argument(httpbin_url):
    url = httpbin_url("put")

    r = requests.put(url, "raw")
    assert r.status_code == 200
    assert r.request.method == "PUT"
    assert r.json()["data"] == "raw"

    r = requests.put(url, data={"a": "b"})
    assert r.json()["form"] == {"a": "b"}

    r = requests.put(url, None)
    echoed = r.json()
    assert echoed["data"] == ""
    assert echoed["form"] == {}


def test_patch_takes_data_as_second_positional_argument(httpbin_url):
    url = httpbin_url("patch")
    send_patch = requests.patch

    r = send_patch(url, {"a": "b"})
    assert r.status_code == 200
    assert r.request.method == "PATCH"
    assert r.json()["form"] == {"a": "b"}

    r = send_patch(url, data=b"bytes")
    assert r.json()["data"] == "bytes"

    r = send_patch(url, None)
    echoed = r.json()
    assert echoed["data"] == ""
    assert echoed["form"] == {}


def test_delete_and_options_pass_keyword_arguments_on(httpbin_url):
    r = requests.delete(httpbin_url("delete"), params={"p": "q"}, data={"x": "1"})
    assert r.status_code == 200
    assert r.request.method == "DELETE"
    echoed = r.json()
    assert echoed["args"] == {"p": "q"}
    assert echoed["form"] == {"x": "1"}

    r = requests.options(httpbin_url("get"), params={"p": "q"})
    assert r.status_code == 200
    assert r.request.method == "OPTIONS"
    assert r.url == httpbin_url("get") + "?p=q"


def test_head_does_not_follow_redirects_unless_asked(httpbin_url):
    url = httpbin_url("redirect", "1")

    r = requests.head(url)
    assert r.status_code == 302
    assert r.history == []
    assert r.url == url
    assert r.headers["Location"] == "/get"
    assert r.is_redirect

    r = requests.head(url, allow_redirects=False)
    assert r.status_code == 302
    assert r.history == []

    r = requests.head(url, allow_redirects=True)
    assert r.status_code == 200
    assert r.request.method == "HEAD"
    assert r.url == httpbin_url("get")
    assert [h.status_code for h in r.history] == [302]


@pytest.mark.parametrize("name", ("get", "request"))
def test_other_functions_follow_redirects_unless_told_not_to(httpbin_url, name):
    url = httpbin_url("redirect", "1")

    def call(**kwargs):
        if name == "get":
            return requests.get(url, **kwargs)
        return requests.request("GET", url, **kwargs)

    r = call()
    assert r.status_code == 200
    assert r.url == httpbin_url("get")
    assert [h.status_code for h in r.history] == [302]

    r = call(allow_redirects=False)
    assert r.status_code == 302
    assert r.url == url
    assert r.history == []


@pytest.mark.parametrize("name", ("post", "put", "patch", "delete"))
def test_307_redirect_keeps_method_and_body(httpbin_url, name):
    functions = {
        "post": requests.post,
        "put": requests.put,
        "patch": requests.patch,
        "delete": requests.delete,
    }
    r = functions[name](
        httpbin_url("redirect-to"),
        data="body",
        params={"url": name, "status_code": 307},
    )
    assert r.status_code == 200
    assert r.url == httpbin_url(name)
    assert r.request.method == name.upper()
    assert [h.status_code for h in r.history] == [307]
    assert r.json()["data"] == "body"


def test_each_call_has_a_session_of_its_own(httpbin_url):
    # A cookie the server sets in one call is sent on within that call's
    # redirect, and is gone in the next call.
    r = requests.get(httpbin_url("cookies/set?k=v"))
    assert r.status_code == 200
    assert r.url == httpbin_url("cookies")
    assert r.json() == {"cookies": {"k": "v"}}
    assert r.history[0].cookies.get_dict() == {"k": "v"}

    r = requests.get(httpbin_url("cookies"))
    assert r.json() == {"cookies": {}}

    r = requests.get(httpbin_url("cookies"), cookies={"mine": "1"})
    assert r.json() == {"cookies": {"mine": "1"}}

    r = requests.get(httpbin_url("cookies"))
    assert r.json() == {"cookies": {}}


def test_same_call_twice_gives_the_same_answer(httpbin_url):
    url = httpbin_url("get")
    first = requests.get(url, params={"n": "1"}, headers={"X-Probe": "a"})
    second = requests.get(url, params={"n": "1"}, headers={"X-Probe": "a"})
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json() == second.json()
    assert first.json()["args"] == {"n": "1"}
    assert first.json()["headers"]["X-Probe"] == "a"


def test_response_body_is_read_unless_streamed(httpbin_url):
    url = httpbin_url("get")
    r = requests.get(url)
    assert r.raw.read() == b""
    assert r.json()["url"] == url

    r = requests.get(url, stream=True)
    body = r.raw.read()
    r.close()
    assert body.startswith(b"{")
    assert b'"url"' in body


@pytest.mark.parametrize(
    "name", ("get", "options", "head", "post", "put", "patch", "delete")
)
def test_every_function_refuses_a_url_without_scheme(name):
    functions = {
        "get": requests.get,
        "options": requests.options,
        "head": requests.head,
        "post": requests.post,
        "put": requests.put,
        "patch": requests.patch,
        "delete": requests.delete,
    }
    with pytest.raises(MissingSchema) as excinfo:
        functions[name]("hiwpefhipowhefopw")
    assert str(excinfo.value) == (
        "Invalid URL 'hiwpefhipowhefopw': No scheme supplied. "
        "Perhaps you meant https://hiwpefhipowhefopw?"
    )


def test_request_refuses_bad_urls():
    with pytest.raises(MissingSchema):
        requests.request("GET", "hiwpefhipowhefopw")
    with pytest.raises(InvalidSchema) as excinfo:
        requests.request("GET", "localhost:3128")
    assert str(excinfo.value) == "No connection adapters were found for 'localhost:3128'"
    with pytest.raises(InvalidURL) as excinfo:
        requests.request("GET", "http://")
    assert str(excinfo.value) == "Invalid URL 'http://': No host supplied"


def test_connection_refused_is_a_connection_error():
    # Connecting to an invalid port should raise a ConnectionError
    with pytest.raises(ConnectionError) as excinfo:
        requests.get("http://localhost:1", timeout=1)
    assert not isinstance(excinfo.value, ProxyError)
    assert excinfo.value.request.url == "http://localhost:1/"
    assert excinfo.value.request.method == "GET"


def test_unparsable_url_is_an_invalid_url():
    # Inputting a URL that cannot be parsed should raise an InvalidURL error
    with pytest.raises(InvalidURL):
        requests.get("http://fe80::5054:ff:fe5a:fc0", timeout=1)


def test_unreachable_proxy_is_a_proxy_error():
    with pytest.raises(ProxyError) as excinfo:
        requests.get("http://localhost:1", proxies={"http": "http://localhost:1"})
    assert isinstance(excinfo.value, ConnectionError)
    assert excinfo.value.request.url == "http://localhost:1/"


def test_entry_points(httpbin_url):
    url = httpbin_url("get")
    session = requests.session()
    assert isinstance(session, requests.Session)
    assert session.get(url).json()["url"] == url
    assert session.head(url).request.method == "HEAD"
    session.close()
    assert requests.get(url).request.method == "GET"
    assert requests.head(url).request.method == "HEAD"
    assert requests.put(httpbin_url("put")).request.method == "PUT"
    send_patch = requests.patch
    assert send_patch(httpbin_url("patch")).request.method == "PATCH"
    assert requests.post(httpbin_url("post")).request.method == "POST"
