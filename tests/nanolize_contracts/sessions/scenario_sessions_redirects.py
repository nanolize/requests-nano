"""Inputs for session settings, adapters and redirects, without a server."""

import io

import urllib3

import requests
from requests.adapters import HTTPAdapter


class RecordingAdapter(HTTPAdapter):
    def __init__(self, replies=()):
        super().__init__()
        self.replies = list(replies)
        self.sent = []
        self.closed = 0

    def send(
        self, request, stream=False, timeout=None, verify=True, cert=None, proxies=None
    ):
        self.sent.append(request)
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


def make_session(replies=()):
    session = requests.Session()
    session.trust_env = False
    adapter = RecordingAdapter(replies)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session, adapter


def make_response(status, headers=None):
    request = requests.Request("GET", "http://test.invalid/start").prepare()
    raw = urllib3.HTTPResponse(
        body=io.BytesIO(b""),
        headers=headers or {},
        status=status,
        preload_content=False,
    )
    return HTTPAdapter().build_response(request, raw)


def trail(adapter):
    return [(request.method, request.url, request.body) for request in adapter.sent]


def scenario_strip_auth_port_and_scheme_table():
    session = requests.Session()
    urls = [
        "http://example.com/",
        "http://example.com:80/",
        "http://example.com:8080/",
        "https://example.com/",
        "https://example.com:443/",
        "https://example.com:8443/",
        "http://EXAMPLE.com/",
        "http://sub.example.com/",
    ]
    return [
        (old, new, session.should_strip_auth(old, new)) for old in urls for new in urls
    ]


def scenario_strip_auth_urls_without_host():
    session = requests.Session()
    return [
        session.should_strip_auth("", ""),
        session.should_strip_auth("/relative", "http://example.com/"),
        session.should_strip_auth("ftp://example.com/", "ftp://example.com:21/"),
        session.should_strip_auth("ws://example.com/", "ws://example.com:80/"),
    ]


def scenario_rebuild_method_every_redirect_status():
    session = requests.Session()
    result = []
    for status in (200, 300, 301, 302, 303, 304, 307, 308):
        for method in ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"):
            prepared = requests.Request(method, "http://test.invalid/next").prepare()
            session.rebuild_method(prepared, make_response(status))
            result.append((status, method, prepared.method))
    return result


def scenario_redirect_target_for_each_status():
    session = requests.Session()
    result = []
    for status in (200, 201, 300, 301, 302, 303, 304, 305, 307, 308, 404):
        response = make_response(status, {"Location": "/to"})
        result.append((status, session.get_redirect_target(response)))
    return result


def scenario_redirect_target_empty_location():
    session = requests.Session()
    return session.get_redirect_target(make_response(302, {"Location": ""}))


def scenario_get_adapter_unknown_scheme():
    return requests.Session().get_adapter("gopher://test.invalid/")


def scenario_get_adapter_empty_url():
    return requests.Session().get_adapter("")


def scenario_mount_order_after_several_mounts():
    session = requests.Session()
    for prefix in ("http://a.invalid/long/path", "ws://", "http://a.invalid", "x"):
        session.mount(prefix, RecordingAdapter())
    session.mount("http://", RecordingAdapter())
    return list(session.adapters)


def scenario_close_called_twice():
    session, adapter = make_session()
    session.close()
    session.close()
    return adapter.closed


def scenario_send_request_object():
    session, _ = make_session()
    return session.send(requests.Request("GET", "http://test.invalid/"))


def scenario_request_without_scheme():
    session, _ = make_session()
    return session.get("test.invalid/path")


def scenario_request_lowercase_method_and_bytes_url():
    session, adapter = make_session()
    response = session.request(
        "query", b"http://test.invalid/a", params={"b": ["1", "2"]}
    )
    return [response.status_code, trail(adapter)]


def scenario_exceeding_max_redirects_of_one():
    session, _ = make_session([(302, {"Location": "/loop"})] * 5)
    session.max_redirects = 1
    return session.get("http://test.invalid/loop")


def scenario_max_redirects_zero_with_redirect():
    session, _ = make_session([(302, {"Location": "/loop"})] * 5)
    session.max_redirects = 0
    return session.get("http://test.invalid/loop")


def scenario_max_redirects_zero_without_redirect():
    session, adapter = make_session()
    session.max_redirects = 0
    return [session.get("http://test.invalid/").status_code, trail(adapter)]


def scenario_put_through_301_302_303_307():
    result = []
    for status in (301, 302, 303, 307):
        session, adapter = make_session([(status, {"Location": "/next"})])
        session.put("http://test.invalid/start", data="body")
        result.append(
            (status, trail(adapter), sorted(k.lower() for k in adapter.sent[1].headers))
        )
    return result


def scenario_redirect_chain_fragments_and_relative_targets():
    session, adapter = make_session(
        [
            (302, {"Location": "../up?x=1"}),
            (301, {"Location": "?only=query"}),
            (307, {"Location": "//other.invalid"}),
            (308, {"Location": "HTTP://Mixed.invalid/Path#Frag"}),
            (303, {"Location": "/sp ace/%7Euser"}),
        ]
    )
    response = session.post("http://test.invalid/a/b/c#first", data={"k": "v"})
    return [response.url, [r.status_code for r in response.history], trail(adapter)]


def scenario_auth_header_along_redirects_between_hosts_and_ports():
    session, adapter = make_session(
        [
            (302, {"Location": "https://test.invalid/secure"}),
            (302, {"Location": "https://test.invalid:8443/port"}),
            (302, {"Location": "https://test.invalid:8443/again"}),
            (302, {"Location": "http://elsewhere.invalid/"}),
        ]
    )
    session.get("http://test.invalid/start", auth=("user", "pass"))
    return [(r.url, r.headers.get("Authorization")) for r in adapter.sent]


def scenario_session_auth_and_headers_along_redirect():
    session, adapter = make_session([(302, {"Location": "http://elsewhere.invalid/"})])
    session.auth = ("user", "pass")
    session.headers = {"X-Token": "t", "Cookie": "manual=1"}
    session.get("http://test.invalid/start")
    return [sorted(r.headers.items()) for r in adapter.sent]


def scenario_session_cookies_sent_and_request_cookies_merged():
    session, adapter = make_session([(302, {"Location": "/next"})])
    session.cookies.set("s", "1")
    session.get("http://test.invalid/start", cookies={"r": "2", "s": "override"})
    return [
        [sorted(r.headers["Cookie"].split("; ")) for r in adapter.sent],
        sorted(session.cookies.get_dict().items()),
    ]


def scenario_head_then_next_request():
    session, adapter = make_session([(301, {"Location": "/moved"})])
    response = session.head("http://test.invalid/start")
    upcoming = response.next
    return [response.status_code, upcoming.method, upcoming.url, trail(adapter)]


def scenario_prepare_request_params_and_none_values():
    session = requests.Session()
    session.trust_env = False
    session.params = {"keep": "1", "drop": "2", "both": "session"}
    session.headers = {"A": "1", "B": "2"}
    prepared = session.prepare_request(
        requests.Request(
            "PoSt",
            "http://test.invalid/p?existing=0",
            params={"drop": None, "both": "request", "new": "3"},
            headers={"b": None, "C": "3"},
            json={"j": [1, 2]},
        )
    )
    return [
        prepared.method,
        prepared.url,
        sorted(prepared.headers.items()),
        prepared.body,
    ]


def scenario_prepare_request_auth_precedence():
    session = requests.Session()
    session.trust_env = False
    result = []
    for session_auth in (None, ("s", "1")):
        for request_auth in (None, ("r", "2")):
            session.auth = session_auth
            prepared = session.prepare_request(
                requests.Request(
                    "GET", "http://url:creds@test.invalid/", auth=request_auth
                )
            )
            result.append(prepared.headers.get("Authorization"))
    return result


def scenario_merge_environment_settings_untrusted_table():
    session = requests.Session()
    session.trust_env = False
    session.proxies = {"http": "http://s.invalid:1"}
    result = []
    for proxies in (None, {}, {"http": None}, {"http": "http://r.invalid:2"}):
        for verify in (None, True, False, "/ca.pem"):
            merged = session.merge_environment_settings(
                "http://test.invalid/", proxies, None, verify, None
            )
            result.append(sorted(merged.items()))
    return result


def scenario_rebuild_proxies_credentials_by_scheme():
    session = requests.Session()
    session.trust_env = False
    result = []
    proxies = {
        "http": "http://user:pw@proxy.invalid:3128",
        "https": "http://user:pw@proxy.invalid:3129",
        "all": "http://all:pw@proxy.invalid:3130",
    }
    for url in ("http://test.invalid/", "https://test.invalid/"):
        for given in (
            proxies,
            {"all": proxies["all"]},
            {"http": "http://user@p.invalid"},
        ):
            prepared = requests.Request(
                "GET", url, headers={"Proxy-Authorization": "old"}
            ).prepare()
            returned = session.rebuild_proxies(prepared, given)
            header = prepared.headers.get("Proxy-Authorization")
            result.append((url, sorted(returned.items()), header))
    return result


def scenario_getstate_of_configured_session():
    session = requests.Session()
    session.auth = ("user", "pass")
    session.max_redirects = 4
    session.stream = True
    state = session.__getstate__()
    return [
        sorted(state),
        state["auth"],
        state["max_redirects"],
        state["stream"],
        state["verify"],
        state["cert"],
        state["trust_env"],
        state["proxies"],
        state["params"],
        sorted(state["adapters"]),
    ]


def scenario_setstate_with_empty_then_partial_state():
    session = requests.Session()
    session.__setstate__({})
    before = [session.max_redirects, session.verify, session.stream]
    session.__setstate__({"max_redirects": 1, "stream": True})
    return [before, session.max_redirects, session.verify, session.stream]
