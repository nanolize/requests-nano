"""Session behavior observed through a recording transport adapter, without a server."""

import io
import pickle

import pytest
import urllib3

import requests
from requests.adapters import HTTPAdapter
from requests.exceptions import InvalidSchema, TooManyRedirects
from requests.sessions import SessionRedirectMixin

PROXY_VARS = ("http_proxy", "https_proxy", "no_proxy", "ftp_proxy", "all_proxy")
CA_VARS = ("REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE")
STATE_KEYS = [
    "adapters",
    "auth",
    "cert",
    "cookies",
    "headers",
    "hooks",
    "max_redirects",
    "params",
    "proxies",
    "stream",
    "trust_env",
    "verify",
]


class RecordingAdapter(HTTPAdapter):
    """Answers every request from a list of (status, headers) and records the calls."""

    def __init__(self, replies=()):
        super().__init__()
        self.replies = list(replies)
        self.sent = []
        self.options = []
        self.closed = 0

    def send(
        self, request, stream=False, timeout=None, verify=True, cert=None, proxies=None
    ):
        self.sent.append(request)
        self.options.append(
            {
                "stream": stream,
                "timeout": timeout,
                "verify": verify,
                "cert": cert,
                "proxies": proxies,
            }
        )
        status, headers = self.replies.pop(0) if self.replies else (200, {})
        raw = urllib3.HTTPResponse(
            body=io.BytesIO(b"payload"),
            headers=headers,
            status=status,
            preload_content=False,
        )
        return self.build_response(request, raw)

    def close(self):
        self.closed += 1


def make_response(status, headers=None, url="http://test.invalid/start"):
    request = requests.Request("GET", url).prepare()
    raw = urllib3.HTTPResponse(
        body=io.BytesIO(b""),
        headers=headers or {},
        status=status,
        preload_content=False,
    )
    return HTTPAdapter().build_response(request, raw)


def make_session(replies=()):
    session = requests.Session()
    session.trust_env = False
    adapter = RecordingAdapter(replies)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session, adapter


@pytest.fixture(autouse=True)
def clean_environ(monkeypatch, tmp_path):
    for var in PROXY_VARS:
        monkeypatch.delenv(var, raising=False)
        monkeypatch.delenv(var.upper(), raising=False)
    for var in CA_VARS:
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("NETRC", str(tmp_path / "no-netrc"))


@pytest.mark.parametrize(
    "old_url, new_url, expected",
    (
        ("http://example.com/foo", "http://example.com/bar", False),
        ("http://example.com/foo", "http://another.com/bar", True),
        ("http://example.com/foo", "https://example.com/bar", False),
        ("http://example.com:80/foo", "https://example.com:443/bar", False),
        ("https://example.com/foo", "http://example.com/bar", True),
        ("http://example.com/foo", "http://example.com:80/bar", False),
        ("https://example.com:443/foo", "https://example.com/bar", False),
        ("http://example.com/foo", "http://example.com:8080/bar", True),
        ("http://example.com:8080/foo", "https://example.com/bar", True),
        ("http://example.com:1234/foo", "https://example.com:4321/bar", True),
        ("https://example.com:8443/foo", "https://example.com:8443/bar", False),
    ),
)
def test_should_strip_auth(old_url, new_url, expected):
    session = requests.Session()
    assert session.should_strip_auth(old_url, new_url) is expected


def test_session_is_a_redirect_mixin():
    session = requests.session()
    assert isinstance(session, requests.Session)
    assert isinstance(session, SessionRedirectMixin)


def test_new_session_defaults():
    session = requests.Session()
    assert session.headers == requests.utils.default_headers()
    assert session.auth is None
    assert session.proxies == {}
    assert session.hooks == {"response": []}
    assert session.params == {}
    assert session.stream is False
    assert session.verify is True
    assert session.cert is None
    assert session.max_redirects == 30
    assert session.trust_env is True
    assert len(session.cookies) == 0
    assert isinstance(session.get_adapter("http://test.invalid/"), HTTPAdapter)
    assert isinstance(session.get_adapter("https://test.invalid/"), HTTPAdapter)


@pytest.mark.parametrize(
    "status, method, expected",
    (
        (303, "POST", "GET"),
        (303, "PUT", "GET"),
        (303, "HEAD", "HEAD"),
        (302, "POST", "GET"),
        (302, "DELETE", "GET"),
        (302, "HEAD", "HEAD"),
        (301, "POST", "GET"),
        (301, "PUT", "PUT"),
        (301, "GET", "GET"),
        (307, "POST", "POST"),
        (308, "POST", "POST"),
    ),
)
def test_rebuild_method(status, method, expected):
    session = requests.Session()
    prepared = requests.Request(method, "http://test.invalid/next").prepare()
    session.rebuild_method(prepared, make_response(status))
    assert prepared.method == expected


def test_get_redirect_target():
    session = requests.Session()
    redirect = make_response(302, {"Location": "/next?a=1"})
    assert session.get_redirect_target(redirect) == "/next?a=1"
    assert session.get_redirect_target(make_response(200, {"Location": "/x"})) is None
    assert session.get_redirect_target(make_response(302)) is None
    assert session.get_redirect_target(make_response(304, {"Location": "/x"})) is None


def test_get_redirect_target_reads_location_as_utf8():
    session = requests.Session()
    location = "/café".encode().decode("latin1")
    response = make_response(301, {"Location": location})
    assert session.get_redirect_target(response) == "/café"


def test_rebuild_auth_strips_authorization_for_another_host():
    session = requests.Session()
    session.trust_env = False
    response = make_response(302, url="http://test.invalid/start")
    other = requests.Request(
        "GET", "http://other.invalid/next", headers={"Authorization": "Basic abc"}
    ).prepare()
    session.rebuild_auth(other, response)
    assert "Authorization" not in other.headers

    same = requests.Request(
        "GET", "http://test.invalid/next", headers={"Authorization": "Basic abc"}
    ).prepare()
    session.rebuild_auth(same, response)
    assert same.headers["Authorization"] == "Basic abc"


def test_rebuild_proxies_sets_proxy_authorization():
    session = requests.Session()
    session.trust_env = False
    proxies = {"http": "http://user:pw@proxy.invalid:3128"}
    prepared = requests.Request("GET", "http://test.invalid/").prepare()
    assert session.rebuild_proxies(prepared, proxies) == proxies
    assert prepared.headers["Proxy-Authorization"] == "Basic dXNlcjpwdw=="


def test_rebuild_proxies_drops_stale_proxy_authorization():
    session = requests.Session()
    session.trust_env = False
    prepared = requests.Request(
        "GET", "http://test.invalid/", headers={"Proxy-Authorization": "Basic old"}
    ).prepare()
    assert session.rebuild_proxies(prepared, {"http": "http://proxy.invalid:1"}) == {
        "http": "http://proxy.invalid:1"
    }
    assert "Proxy-Authorization" not in prepared.headers
    assert session.rebuild_proxies(prepared, None) == {}


def test_rebuild_proxies_reads_environment(monkeypatch):
    monkeypatch.setenv("http_proxy", "http://envproxy.invalid:8080")
    prepared = requests.Request("GET", "http://test.invalid/").prepare()

    trusting = requests.Session()
    assert trusting.rebuild_proxies(prepared, {}) == {
        "http": "http://envproxy.invalid:8080"
    }
    assert trusting.rebuild_proxies(prepared, {"http": "http://own.invalid:1"}) == {
        "http": "http://own.invalid:1"
    }

    monkeypatch.setenv("no_proxy", "test.invalid")
    assert trusting.rebuild_proxies(prepared, {}) == {}

    monkeypatch.delenv("no_proxy")
    distrusting = requests.Session()
    distrusting.trust_env = False
    assert distrusting.rebuild_proxies(prepared, {}) == {}


def test_merge_environment_settings_without_environment():
    session = requests.Session()
    session.trust_env = False
    session.proxies = {"http": "http://a.invalid:1", "ftp": "http://f.invalid:1"}
    session.verify = "/session/ca.pem"
    session.cert = "/session/cert.pem"
    session.stream = True
    request_proxies = {"https": "http://b.invalid:1", "ftp": None}
    merged = session.merge_environment_settings(
        "http://test.invalid/", request_proxies, None, None, None
    )
    assert merged == {
        "proxies": {"http": "http://a.invalid:1", "https": "http://b.invalid:1"},
        "stream": True,
        "verify": "/session/ca.pem",
        "cert": "/session/cert.pem",
    }
    explicit = session.merge_environment_settings(
        "http://test.invalid/", {}, False, False, ("c.pem", "k.pem")
    )
    assert explicit["stream"] is False
    assert explicit["verify"] is False
    assert explicit["cert"] == ("c.pem", "k.pem")
    assert explicit["proxies"] == {
        "http": "http://a.invalid:1",
        "ftp": "http://f.invalid:1",
    }


def test_merge_environment_settings_with_environment(monkeypatch):
    monkeypatch.setenv("http_proxy", "http://envproxy.invalid:8080")
    monkeypatch.setenv("REQUESTS_CA_BUNDLE", "/env/ca.pem")
    session = requests.Session()
    url = "http://test.invalid/"

    merged = session.merge_environment_settings(url, {}, None, None, None)
    assert merged["proxies"] == {"http": "http://envproxy.invalid:8080"}
    assert merged["verify"] == "/env/ca.pem"
    assert merged["stream"] is False
    assert merged["cert"] is None

    own = session.merge_environment_settings(
        url, {"http": "http://own.invalid:1"}, None, False, None
    )
    assert own["proxies"] == {"http": "http://own.invalid:1"}
    assert own["verify"] is False

    bypassed = session.merge_environment_settings(
        url, {"no_proxy": "test.invalid"}, None, "/own/ca.pem", None
    )
    assert bypassed["proxies"] == {"no_proxy": "test.invalid"}
    assert bypassed["verify"] == "/own/ca.pem"

    session.trust_env = False
    ignored = session.merge_environment_settings(url, {}, None, None, None)
    assert ignored["proxies"] == {}
    assert ignored["verify"] is True


def test_prepare_request_merges_session_settings():
    session = requests.Session()
    session.trust_env = False
    session.headers = {"X-Session": "s", "X-Both": "session", "X-Drop": "gone"}
    session.params = {"a": "1"}
    session.auth = ("user", "pass")
    session.cookies.set("sc", "1")
    request = requests.Request(
        "get",
        "http://test.invalid/path",
        headers={"x-both": "request", "X-Drop": None},
        params={"b": "2"},
        cookies={"rc": "2"},
    )
    prepared = session.prepare_request(request)
    assert prepared.method == "GET"
    assert prepared.url == "http://test.invalid/path?a=1&b=2"
    assert prepared.headers["X-Session"] == "s"
    assert prepared.headers["X-Both"] == "request"
    assert "X-Drop" not in prepared.headers
    assert prepared.headers["Authorization"] == "Basic dXNlcjpwYXNz"
    assert sorted(prepared.headers["Cookie"].split("; ")) == ["rc=2", "sc=1"]
    assert session.cookies.get_dict() == {"sc": "1"}
    assert session.headers == {"X-Session": "s", "X-Both": "session", "X-Drop": "gone"}

    overriding = requests.Request(
        "POST", "http://test.invalid/path", auth=("other", "secret"), data={"k": "v"}
    )
    prepared = session.prepare_request(overriding)
    assert prepared.headers["Authorization"] == "Basic b3RoZXI6c2VjcmV0"
    assert prepared.body == "k=v"


def test_prepare_request_without_session_settings():
    session = requests.Session()
    session.trust_env = False
    prepared = session.prepare_request(requests.Request("GET", "http://test.invalid/"))
    assert prepared.url == "http://test.invalid/"
    assert prepared.body is None
    assert "Authorization" not in prepared.headers
    assert "Cookie" not in prepared.headers
    assert prepared.headers == requests.utils.default_headers()
    assert prepared.hooks == {"response": []}


def test_get_adapter_prefers_the_longest_prefix():
    session = requests.Session()
    short = RecordingAdapter()
    long = RecordingAdapter()
    session.mount("http://test.invalid", short)
    session.mount("http://test.invalid/api", long)
    assert session.get_adapter("http://test.invalid/api/v1") == long
    assert session.get_adapter("http://test.invalid/other") == short
    assert session.get_adapter("HTTP://TEST.INVALID/API/v1") == long
    assert session.get_adapter("http://elsewhere.invalid/") not in (short, long)
    assert list(session.adapters) == [
        "http://test.invalid/api",
        "http://test.invalid",
        "https://",
        "http://",
    ]

    replacement = RecordingAdapter()
    session.mount("http://test.invalid", replacement)
    assert session.get_adapter("http://test.invalid/other") == replacement


def test_get_adapter_rejects_unknown_scheme():
    session = requests.Session()
    with pytest.raises(InvalidSchema) as error:
        session.get_adapter("ftp://test.invalid/file")
    assert (
        str(error.value)
        == "No connection adapters were found for 'ftp://test.invalid/file'"
    )
    with pytest.raises(InvalidSchema):
        session.get("localhost:3128")


def test_close_closes_every_adapter_each_time():
    session = requests.Session()
    first = RecordingAdapter()
    second = RecordingAdapter()
    session.mount("http://", first)
    session.mount("https://", second)
    assert (first.closed, second.closed) == (0, 0)
    session.close()
    assert (first.closed, second.closed) == (1, 1)
    session.close()
    assert (first.closed, second.closed) == (2, 2)


def test_context_manager_closes_on_exit():
    session, adapter = make_session()
    with session as entered:
        assert entered == session
        response = entered.get("http://test.invalid/")
        assert response.status_code == 200
        assert adapter.closed == 0
    assert adapter.closed == 2


def test_context_manager_closes_after_an_error():
    session, adapter = make_session()
    with pytest.raises(KeyError):
        with session:
            raise KeyError("boom")
    assert adapter.closed == 2


def test_getstate_and_setstate():
    session = requests.Session()
    state = session.__getstate__()
    assert sorted(state) == STATE_KEYS
    assert state["max_redirects"] == 30
    assert state["verify"] is True
    assert state["trust_env"] is True
    assert state["stream"] is False
    assert state["proxies"] == {}
    assert state["params"] == {}
    assert state["auth"] is None
    assert state["cert"] is None
    assert state["hooks"] == {"response": []}
    assert state["headers"] == requests.utils.default_headers()

    session.__setstate__({"max_redirects": 3, "verify": False})
    assert session.max_redirects == 3
    assert session.verify is False
    assert session.__getstate__()["max_redirects"] == 3


def test_pickle_round_trip_keeps_settings():
    session = requests.Session()
    session.headers["X-Kept"] = "yes"
    session.auth = ("user", "pass")
    session.params = {"p": "1"}
    session.proxies = {"http": "http://proxy.invalid:1"}
    session.max_redirects = 7
    session.trust_env = False
    session.verify = "/ca.pem"
    session.cookies.set("c", "v")

    restored = pickle.loads(pickle.dumps(session))
    assert isinstance(restored, requests.Session)
    assert restored.headers == session.headers
    assert restored.headers["X-Kept"] == "yes"
    assert restored.auth == ("user", "pass")
    assert restored.params == {"p": "1"}
    assert restored.proxies == {"http": "http://proxy.invalid:1"}
    assert restored.max_redirects == 7
    assert restored.trust_env is False
    assert restored.verify == "/ca.pem"
    assert restored.cookies.get_dict() == {"c": "v"}
    assert list(restored.adapters) == ["https://", "http://"]


@pytest.mark.parametrize(
    "verb, method",
    (
        ("get", "GET"),
        ("options", "OPTIONS"),
        ("head", "HEAD"),
        ("post", "POST"),
        ("put", "PUT"),
        ("patch", "PATCH"),
        ("delete", "DELETE"),
    ),
)
def test_verb_methods_send_their_method(verb, method):
    session, adapter = make_session()
    calls = {
        "get": session.get,
        "options": session.options,
        "head": session.head,
        "post": session.post,
        "put": session.put,
        "patch": session.patch,
        "delete": session.delete,
    }
    call = calls[verb]
    response = call("http://test.invalid/item")
    assert isinstance(response, requests.Response)
    assert response.status_code == 200
    assert len(adapter.sent) == 1
    assert adapter.sent[0].method == method
    assert adapter.sent[0].url == "http://test.invalid/item"
    assert response.request.method == method
    assert response.history == []


def test_verb_methods_pass_params_and_bodies():
    session, adapter = make_session()
    session.get("http://test.invalid/item", {"q": "1"})
    session.post("http://test.invalid/item", {"k": "v"})
    session.post("http://test.invalid/item", json={"k": 1})
    session.put("http://test.invalid/item", b"raw")
    patch_call = session.patch
    patch_call("http://test.invalid/item", "text")
    session.request("delete", b"http://test.invalid/item", params={"z": "9"})
    sent = adapter.sent
    assert sent[0].url == "http://test.invalid/item?q=1"
    assert sent[0].body is None
    assert sent[1].body == "k=v"
    assert sent[1].headers["Content-Type"] == "application/x-www-form-urlencoded"
    assert sent[2].body == b'{"k": 1}'
    assert sent[2].headers["Content-Type"] == "application/json"
    assert sent[3].body == b"raw"
    assert sent[4].body == "text"
    assert sent[5].method == "DELETE"
    assert sent[5].url == "http://test.invalid/item?z=9"


@pytest.mark.parametrize(
    "verb, followed",
    (
        ("get", True),
        ("options", True),
        ("post", True),
        ("delete", True),
        ("head", False),
    ),
)
def test_redirects_are_followed_except_for_head(verb, followed):
    session, adapter = make_session([(302, {"Location": "/next"})])
    calls = {
        "get": session.get,
        "options": session.options,
        "post": session.post,
        "delete": session.delete,
        "head": session.head,
    }
    response = calls[verb]("http://test.invalid/start")
    if followed:
        assert response.status_code == 200
        assert response.url == "http://test.invalid/next"
        assert [r.status_code for r in response.history] == [302]
        assert response.history[0].url == "http://test.invalid/start"
        assert [r.url for r in adapter.sent] == [
            "http://test.invalid/start",
            "http://test.invalid/next",
        ]
        assert response.next is None
    else:
        assert response.status_code == 302
        assert response.history == []
        assert len(adapter.sent) == 1
        assert response.next.url == "http://test.invalid/next"
        assert response.next.method == "HEAD"


def test_allow_redirects_can_be_overridden():
    session, adapter = make_session([(301, {"Location": "/next"})])
    response = session.get("http://test.invalid/start", allow_redirects=False)
    assert response.status_code == 301
    assert len(adapter.sent) == 1
    assert response.next.url == "http://test.invalid/next"

    session, adapter = make_session([(301, {"Location": "/next"})])
    response = session.head("http://test.invalid/start", allow_redirects=True)
    assert response.status_code == 200
    assert [r.method for r in adapter.sent] == ["HEAD", "HEAD"]


@pytest.mark.parametrize(
    "status, method, body, has_length",
    (
        (301, "GET", None, False),
        (302, "GET", None, False),
        (303, "GET", None, False),
        (307, "POST", "k=v", True),
        (308, "POST", "k=v", True),
    ),
)
def test_post_redirect_method_and_body(status, method, body, has_length):
    session, adapter = make_session([(status, {"Location": "/next"})])
    response = session.post("http://test.invalid/start", data={"k": "v"})
    assert response.status_code == 200
    first, second = adapter.sent
    assert first.method == "POST"
    assert first.body == "k=v"
    assert second.method == method
    assert second.body == body
    assert ("Content-Length" in second.headers) is has_length
    assert ("Content-Type" in second.headers) is has_length


def test_redirect_targets_are_resolved():
    session, adapter = make_session(
        [
            (302, {"Location": "/a b"}),
            (302, {"Location": "//other.invalid/c"}),
            (302, {"Location": "https://secure.invalid/d#new"}),
            (302, {"Location": "e"}),
        ]
    )
    response = session.get("http://test.invalid/start#frag")
    assert [r.url for r in adapter.sent] == [
        "http://test.invalid/start#frag",
        "http://test.invalid/a%20b#frag",
        "http://other.invalid/c#frag",
        "https://secure.invalid/d#new",
        "https://secure.invalid/e#new",
    ]
    assert response.url == "https://secure.invalid/e#new"
    assert len(response.history) == 4
    assert [len(r.history) for r in response.history] == [0, 1, 2, 3]


def test_too_many_redirects():
    replies = [(302, {"Location": "/loop"})] * 10
    session, adapter = make_session(replies)
    session.max_redirects = 2
    with pytest.raises(TooManyRedirects) as error:
        session.get("http://test.invalid/loop")
    assert str(error.value) == "Exceeded 2 redirects."
    assert len(error.value.response.history) == 2
    assert error.value.response.status_code == 302
    assert len(adapter.sent) == 3

    session, adapter = make_session(
        [(302, {"Location": "/a"}), (302, {"Location": "/b"})]
    )
    session.max_redirects = 2
    response = session.get("http://test.invalid/start")
    assert response.status_code == 200
    assert len(response.history) == 2


def test_authorization_is_stripped_on_redirect_to_another_host():
    session, adapter = make_session(
        [
            (302, {"Location": "/same"}),
            (302, {"Location": "http://other.invalid/away"}),
        ]
    )
    response = session.get("http://test.invalid/start", auth=("user", "pass"))
    assert response.url == "http://other.invalid/away"
    first, second, third = adapter.sent
    assert first.headers["Authorization"] == "Basic dXNlcjpwYXNz"
    assert second.headers["Authorization"] == "Basic dXNlcjpwYXNz"
    assert "Authorization" not in third.headers


def test_send_passes_session_and_request_settings_to_the_adapter():
    session, adapter = make_session()
    session.verify = "/session/ca.pem"
    session.cert = "/session/cert.pem"
    session.proxies = {"http": "http://proxy.invalid:1"}
    prepared = requests.Request("GET", "http://test.invalid/").prepare()

    session.send(prepared)
    assert adapter.options[0] == {
        "stream": False,
        "timeout": None,
        "verify": "/session/ca.pem",
        "cert": "/session/cert.pem",
        "proxies": {"http": "http://proxy.invalid:1"},
    }

    session.send(
        prepared, stream=True, timeout=3, verify=False, cert="c.pem", proxies={}
    )
    assert adapter.options[1] == {
        "stream": True,
        "timeout": 3,
        "verify": False,
        "cert": "c.pem",
        "proxies": {},
    }

    session.get(
        "http://test.invalid/",
        timeout=(1, 2),
        verify=False,
        proxies={"https": "http://other.invalid:2"},
    )
    assert adapter.options[2] == {
        "stream": False,
        "timeout": (1, 2),
        "verify": False,
        "cert": "/session/cert.pem",
        "proxies": {
            "http": "http://proxy.invalid:1",
            "https": "http://other.invalid:2",
        },
    }


def test_send_rejects_an_unprepared_request_before_using_the_adapter():
    session, adapter = make_session()
    with pytest.raises(ValueError) as error:
        session.send(requests.Request("GET", "http://test.invalid/"))
    assert str(error.value) == "You can only send PreparedRequests."
    assert adapter.sent == []


def test_response_hooks_run_for_every_response():
    seen = []

    def session_hook(response, **kwargs):
        seen.append(("session", response.status_code, sorted(kwargs)))

    def request_hook(response, **kwargs):
        seen.append(("request", response.status_code, sorted(kwargs)))

    names = ["cert", "proxies", "stream", "timeout", "verify"]
    session, adapter = make_session([(302, {"Location": "/next"})])
    session.hooks["response"].append(session_hook)
    session.get("http://test.invalid/start")
    assert seen == [("session", 302, names), ("session", 200, names)]

    del seen[:]
    session.get("http://test.invalid/start", hooks={"response": request_hook})
    assert seen == [("request", 200, names)]
    assert len(adapter.sent) == 3


def test_hook_may_replace_the_response():
    replacement = make_response(204, url="http://test.invalid/replaced")

    def hook(response, **kwargs):
        return replacement

    session, adapter = make_session()
    response = session.get("http://test.invalid/", hooks={"response": hook})
    assert response.status_code == 204
    assert response.url == "http://test.invalid/replaced"
    assert len(adapter.sent) == 1


def test_resolve_redirects_yields_each_followed_response():
    session, adapter = make_session(
        [
            (302, {"Location": "/one"}),
            (302, {"Location": "/two"}),
            (200, {}),
        ]
    )
    prepared = session.prepare_request(requests.Request("GET", "http://test.invalid/"))
    first = session.send(prepared, allow_redirects=False)
    assert first.status_code == 302
    followed = list(session.resolve_redirects(first, prepared))
    assert [r.status_code for r in followed] == [302, 200]
    assert [r.url for r in followed] == [
        "http://test.invalid/one",
        "http://test.invalid/two",
    ]
    assert len(adapter.sent) == 3

    final = followed[-1]
    assert list(session.resolve_redirects(final, final.request)) == []
    assert len(adapter.sent) == 3


def test_resolve_redirects_can_yield_requests_without_sending():
    session, adapter = make_session([(303, {"Location": "/next"})])
    prepared = session.prepare_request(
        requests.Request("POST", "http://test.invalid/", data={"k": "v"})
    )
    first = session.send(prepared, allow_redirects=False)
    upcoming = next(session.resolve_redirects(first, prepared, yield_requests=True))
    assert isinstance(upcoming, requests.PreparedRequest)
    assert upcoming.method == "GET"
    assert upcoming.url == "http://test.invalid/next"
    assert upcoming.body is None
    assert len(adapter.sent) == 1
    assert prepared.method == "POST"
    assert prepared.body == "k=v"
