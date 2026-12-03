from __future__ import annotations

import os
import sys
import time
from collections import OrderedDict
from collections.abc import Generator, Mapping, MutableMapping
from datetime import timedelta
from typing import TYPE_CHECKING, Any

from ._internal_utils import to_native_string
from .adapters import HTTPAdapter
from .auth import _basic_auth_str
from .compat import cookielib, urljoin, urlparse
from .cookies import (
    RequestsCookieJar,
    cookiejar_from_dict,
    extract_cookies_to_jar,
    merge_cookies,
)
from .exceptions import (
    ChunkedEncodingError,
    ContentDecodingError,
    InvalidSchema,
    TooManyRedirects,
)
from .hooks import default_hooks, dispatch_hook

# Some names below are only re-exported: they were defined or used here once.
from .models import (  # noqa: F401
    DEFAULT_REDIRECT_LIMIT,
    REDIRECT_STATI,
    PreparedRequest,
    Request,
    Response,
)
from .status_codes import codes
from .structures import CaseInsensitiveDict
from .utils import (  # noqa: F401
    DEFAULT_PORTS,
    default_headers,
    get_auth_from_url,
    get_environ_proxies,
    get_netrc_auth,
    requote_uri,
    resolve_proxies,
    rewind_body,
    should_bypass_proxies,
    to_key_val_list,
)

if TYPE_CHECKING:
    from http.cookiejar import CookieJar

    from typing_extensions import Self, Unpack

    from . import _types as _t
    from .adapters import BaseAdapter

# The more accurate clock of the platform.
if sys.platform == "win32":
    preferred_clock = time.perf_counter
else:
    preferred_clock = time.time


def merge_setting(
    request_setting: Any, session_setting: Any, dict_class: type = OrderedDict
) -> Any:
    """The setting of a request, completed by the session's: the request's
    wins, mappings are merged into a ``dict_class``, and a key set to None is
    left out.
    """
    if session_setting is None:
        return request_setting
    if request_setting is None:
        return session_setting
    if not (
        isinstance(session_setting, Mapping) and isinstance(request_setting, Mapping)
    ):
        return request_setting

    merged = dict_class(to_key_val_list(session_setting))
    merged.update(to_key_val_list(request_setting))
    for key in [key for key, value in merged.items() if value is None]:
        del merged[key]
    return merged


def merge_hooks(
    request_hooks: _t.HooksType,
    session_hooks: _t.HooksType,
    dict_class: type = OrderedDict,
) -> _t.HooksType:
    # A side without response hooks must not empty the other's.
    if session_hooks is None or session_hooks.get("response") == []:
        return request_hooks
    if request_hooks is None or request_hooks.get("response") == []:
        return session_hooks
    return merge_setting(request_hooks, session_hooks, dict_class)


class SessionRedirectMixin:
    max_redirects: int
    trust_env: bool
    cookies: RequestsCookieJar

    def send(self, request: PreparedRequest, **kwargs: Any) -> Response: ...

    def get_redirect_target(self, resp: Response) -> str | None:
        # Called at least twice per redirect response: a subclass may want to
        # cache its answer on the response.
        if resp.is_redirect:
            # http.client decodes headers as latin1, but a non-ASCII location
            # is far more often UTF-8.
            return to_native_string(resp.headers["location"].encode("latin1"), "utf8")
        return None

    def should_strip_auth(self, old_url: str, new_url: str) -> bool:
        old = urlparse(old_url)
        new = urlparse(new_url)
        if old.hostname != new.hostname:
            return True
        # http -> https on the standard ports keeps the header: not in
        # RFC 7235, but what earlier versions allowed.
        if (
            old.scheme == "http"
            and old.port in (80, None)
            and new.scheme == "https"
            and new.port in (443, None)
        ):
            return False

        same_scheme = old.scheme == new.scheme
        default_port = (DEFAULT_PORTS.get(old.scheme), None)
        if same_scheme and old.port in default_port and new.port in default_port:
            return False
        return old.port != new.port or not same_scheme

    def resolve_redirects(
        self,
        resp: Response,
        req: PreparedRequest,
        stream: bool = False,
        timeout: _t.TimeoutType = None,
        verify: _t.VerifyType = True,
        cert: _t.CertType = None,
        proxies: dict[str, str] | None = None,
        yield_requests: bool = False,
        **adapter_kwargs: Any,
    ) -> Generator[Response, None, None]:
        """Follow the redirects from ``resp`` and yield each response, or with
        yield_requests the next request, unsent.
        """
        history: list[Response] = []

        url = self.get_redirect_target(resp)
        previous_fragment = urlparse(req.url).fragment
        while url:
            prepared_request = req.copy()

            resp.history = history[:]
            history.append(resp)

            try:
                # reading the body frees the socket
                resp.content
            except (ChunkedEncodingError, ContentDecodingError, RuntimeError):
                resp.raw.read(decode_content=False)

            if len(resp.history) >= self.max_redirects:
                raise TooManyRedirects(
                    f"Exceeded {self.max_redirects} redirects.", response=resp
                )

            resp.close()

            # a location without a scheme (RFC 1808 section 4)
            if url.startswith("//"):
                url = f"{to_native_string(urlparse(resp.url).scheme)}:{url}"

            # A location without a fragment inherits the previous one (RFC 7231 7.1.2).
            parsed = urlparse(url)
            if parsed.fragment == "" and previous_fragment:
                parsed = parsed._replace(fragment=previous_fragment)
            elif parsed.fragment:
                previous_fragment = parsed.fragment
            url = parsed.geturl()

            # A relative location is resolved against the URL of the response.
            if parsed.netloc:
                url = requote_uri(url)
            else:
                url = urljoin(resp.url, requote_uri(url))

            prepared_request.url = to_native_string(url)

            self.rebuild_method(prepared_request, resp)

            headers = prepared_request.headers
            # Only 307 and 308 send the body again (issues 1084 and 3490).
            if resp.status_code not in (
                codes.temporary_redirect,
                codes.permanent_redirect,
            ):
                for header in ("Content-Length", "Content-Type", "Transfer-Encoding"):
                    headers.pop(header, None)
                prepared_request.body = None

            headers.pop("Cookie", None)

            # The cookies of the response are extracted against the request
            # that was sent, not against the copy being changed here.
            extract_cookies_to_jar(prepared_request._cookies, req, resp.raw)
            merge_cookies(prepared_request._cookies, self.cookies)
            prepared_request.prepare_cookies(prepared_request._cookies)

            proxies = self.rebuild_proxies(prepared_request, proxies)
            self.rebuild_auth(prepared_request, resp)

            # A failed tell() left an object() as the position, so that
            # rewinding raises instead of the connection hanging.
            if prepared_request._body_position is not None and (
                "Content-Length" in headers or "Transfer-Encoding" in headers
            ):
                rewind_body(prepared_request)

            req = prepared_request

            if yield_requests:
                yield req  # type: ignore[misc]
            else:
                resp = self.send(
                    req,
                    stream=stream,
                    timeout=timeout,
                    verify=verify,
                    cert=cert,
                    proxies=proxies,
                    allow_redirects=False,
                    **adapter_kwargs,
                )

                extract_cookies_to_jar(self.cookies, prepared_request, resp.raw)

                url = self.get_redirect_target(resp)
                yield resp

    def rebuild_auth(
        self, prepared_request: PreparedRequest, response: Response
    ) -> None:
        """Drop the Authorization header when the redirect leaves the host,
        and apply the credentials .netrc has for the new one.
        """
        headers = prepared_request.headers
        old_url = response.request.url
        url = prepared_request.url

        if "Authorization" in headers and self.should_strip_auth(old_url, url):
            del headers["Authorization"]

        new_auth = get_netrc_auth(url) if self.trust_env else None
        if new_auth is not None:
            prepared_request.prepare_auth(new_auth)

    def rebuild_proxies(
        self,
        prepared_request: PreparedRequest,
        proxies: dict[str, str] | None,
    ) -> dict[str, str]:
        """Resolve the proxies again for the URL of the redirect, which
        NO_PROXY may cover, and replace the Proxy-Authorization header.
        """
        headers = prepared_request.headers
        scheme = urlparse(prepared_request.url).scheme
        new_proxies = resolve_proxies(prepared_request, proxies, self.trust_env)

        if "Proxy-Authorization" in headers:
            del headers["Proxy-Authorization"]

        try:
            username, password = get_auth_from_url(new_proxies[scheme])
        except KeyError:
            username, password = None, None

        # Not for https: there urllib3 authorizes the tunnel itself, and the
        # header would leak to the server.
        if not scheme.startswith("https") and username and password:
            headers["Proxy-Authorization"] = _basic_auth_str(username, password)

        return new_proxies

    def rebuild_method(
        self, prepared_request: PreparedRequest, response: Response
    ) -> None:
        method = prepared_request.method
        status = response.status_code

        # 303 (RFC 7231 6.4.4) and, as browsers do, 302 turn anything but HEAD
        # into GET; 301 does so for POST only (issue 1704).
        if (status in (codes.see_other, codes.found) and method != "HEAD") or (
            status == codes.moved and method == "POST"
        ):
            method = "GET"

        prepared_request.method = method


class Session(SessionRedirectMixin):
    """Keeps cookies, connection pools and default settings across requests;
    usable as a context manager.
    """

    # sent with every request
    headers: CaseInsensitiveDict[str]
    auth: _t.AuthType
    # scheme, or scheme and host, -> proxy URL,
    # e.g. {'http': 'foo.bar:3128', 'http://host.name': 'foo.bar:4012'}
    proxies: dict[str, str]
    hooks: dict[str, list[_t.HookType]]
    # query parameters for every request; a value may be a list
    params: MutableMapping[str, Any]
    stream: bool
    # True, False (accept any certificate: testing only) or the path of a CA bundle
    verify: _t.VerifyType
    # path of a client certificate file (.pem), or a ('cert', 'key') pair
    cert: _t.CertType
    max_redirects: int
    # whether the environment gives proxies, .netrc authentication and CA bundles
    trust_env: bool
    # any cookielib.CookieJar may replace it
    cookies: RequestsCookieJar
    adapters: MutableMapping[str, BaseAdapter]

    __attrs__: list[str] = [
        "headers",
        "cookies",
        "auth",
        "proxies",
        "hooks",
        "params",
        "verify",
        "cert",
        "adapters",
        "stream",
        "trust_env",
        "max_redirects",
    ]

    def __init__(self) -> None:
        self.headers = default_headers()
        self.auth = None
        self.proxies = {}
        self.hooks = default_hooks()
        self.params = {}
        self.stream = False
        self.verify = True
        self.cert = None
        self.max_redirects = DEFAULT_REDIRECT_LIMIT
        self.trust_env = True
        self.cookies = cookiejar_from_dict({})
        self.adapters = OrderedDict()
        self.mount("https://", HTTPAdapter())
        self.mount("http://", HTTPAdapter())

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def prepare_request(self, request: Request) -> PreparedRequest:
        """Prepare ``request`` with the settings of the session merged in."""
        cookies = request.cookies or {}
        if not isinstance(cookies, cookielib.CookieJar):
            cookies = cookiejar_from_dict(cookies)
        merged_cookies = merge_cookies(
            merge_cookies(RequestsCookieJar(), self.cookies), cookies
        )

        # .netrc only when neither the request nor the session has auth
        auth = request.auth
        if self.trust_env and not auth and not self.auth:
            auth = get_netrc_auth(request.url)

        p = PreparedRequest()
        p.prepare(
            method=request.method.upper(),
            url=request.url,
            files=request.files,
            data=request.data,
            json=request.json,
            headers=merge_setting(
                request.headers, self.headers, dict_class=CaseInsensitiveDict
            ),
            params=merge_setting(request.params, self.params),
            auth=merge_setting(auth, self.auth),
            cookies=merged_cookies,
            hooks=merge_hooks(request.hooks, self.hooks),
        )
        return p

    def request(
        self,
        method: str,
        url: _t.UriType,
        params: _t.ParamsType = None,
        data: _t.DataType = None,
        headers: _t.HeadersType = None,
        cookies: RequestsCookieJar | CookieJar | dict[str, str] | None = None,
        files: _t.FilesType = None,
        auth: _t.AuthType = None,
        timeout: _t.TimeoutType = None,
        allow_redirects: bool = True,
        proxies: dict[str, str] | None = None,
        hooks: _t.HooksInputType | None = None,
        stream: bool | None = None,
        verify: _t.VerifyType | None = None,
        cert: _t.CertType = None,
        json: _t.JsonType = None,
    ) -> Response:
        """Build a Request, prepare it and send it.

        :param params: dictionary, list of tuples or bytes for the query string.
        :param data: dictionary, list of tuples, bytes or file-like object
            for the body.
        :param json: object to send as JSON, when there is neither data nor files.
        :param files: ``'name': file-like`` or ``'name': tuple`` for a
            multipart upload; the tuple is ``(filename, fileobj)`` with an
            optional content type and an optional mapping of headers.
        :param auth: (user, password) tuple or a callable.
        :param timeout: seconds to wait for the server to send data, or a
            (connect timeout, read timeout) tuple.
        :param proxies: scheme, or scheme and host, to the URL of the proxy.
        :param hooks: hook name to a callable or a list of callables.
        :param stream: False (default) downloads the content at once.
        :param verify: whether to verify the TLS certificate of the server,
            or the path of a CA bundle. False accepts any certificate.
        :param cert: path of a client certificate file (.pem), or a
            ('cert', 'key') pair.
        """
        if isinstance(url, bytes):
            url = url.decode("utf-8")

        req = Request(
            method=method.upper(),
            url=url,
            headers=headers,
            files=files,
            data=data or {},
            json=json,
            params=params or {},
            auth=auth,
            cookies=cookies,
            hooks=hooks,
        )
        prep = self.prepare_request(req)

        settings = self.merge_environment_settings(
            prep.url, proxies or {}, stream, verify, cert
        )
        send_kwargs = {"timeout": timeout, "allow_redirects": allow_redirects}
        send_kwargs.update(settings)
        return self.send(prep, **send_kwargs)

    def get(
        self,
        url: _t.UriType,
        params: _t.ParamsType = None,
        **kwargs: Unpack[_t.GetKwargs],
    ) -> Response:
        kwargs.setdefault("allow_redirects", True)
        return self.request("GET", url, params=params, **kwargs)

    def options(self, url: _t.UriType, **kwargs: Unpack[_t.RequestKwargs]) -> Response:
        kwargs.setdefault("allow_redirects", True)
        return self.request("OPTIONS", url, **kwargs)

    def head(self, url: _t.UriType, **kwargs: Unpack[_t.RequestKwargs]) -> Response:
        # HEAD does not follow redirects unless asked to.
        kwargs.setdefault("allow_redirects", False)
        return self.request("HEAD", url, **kwargs)

    def post(
        self,
        url: _t.UriType,
        data: _t.DataType = None,
        json: _t.JsonType = None,
        **kwargs: Unpack[_t.PostKwargs],
    ) -> Response:
        return self.request("POST", url, data=data, json=json, **kwargs)

    def put(
        self, url: _t.UriType, data: _t.DataType = None, **kwargs: Unpack[_t.DataKwargs]
    ) -> Response:
        return self.request("PUT", url, data=data, **kwargs)

    def patch(
        self, url: _t.UriType, data: _t.DataType = None, **kwargs: Unpack[_t.DataKwargs]
    ) -> Response:
        return self.request("PATCH", url, data=data, **kwargs)

    def delete(self, url: _t.UriType, **kwargs: Unpack[_t.RequestKwargs]) -> Response:
        return self.request("DELETE", url, **kwargs)

    def send(self, request: PreparedRequest, **kwargs: Any) -> Response:
        # Hooks get the same keyword arguments, so that they can send the
        # request again.
        kwargs.setdefault("stream", self.stream)
        kwargs.setdefault("verify", self.verify)
        kwargs.setdefault("cert", self.cert)
        if "proxies" not in kwargs:
            kwargs["proxies"] = resolve_proxies(request, self.proxies, self.trust_env)

        if isinstance(request, Request):
            raise ValueError("You can only send PreparedRequests.")

        allow_redirects = kwargs.pop("allow_redirects", True)
        stream = kwargs.get("stream")
        hooks = request.hooks

        adapter = self.get_adapter(url=request.url)

        start = preferred_clock()
        r = adapter.send(request, **kwargs)
        r.elapsed = timedelta(seconds=preferred_clock() - start)

        r = dispatch_hook("response", hooks, r, **kwargs)

        # A hook may have made requests of its own: keep their cookies too.
        if r.history:
            for resp in r.history:
                extract_cookies_to_jar(self.cookies, resp.request, resp.raw)
        extract_cookies_to_jar(self.cookies, request, r.raw)

        if allow_redirects:
            history = list(self.resolve_redirects(r, request, **kwargs))
            if history:
                # The last response is returned, with the others as its history.
                history.insert(0, r)
                r = history.pop()
                r.history = history
        else:
            # For Response.next: the request the redirect leads to.
            try:
                r._next = next(
                    self.resolve_redirects(r, request, yield_requests=True, **kwargs)
                )
            except StopIteration:
                pass

        if not stream:
            r.content

        return r

    def merge_environment_settings(
        self,
        url: str,
        proxies: dict[str, str] | None,
        stream: bool | None,
        verify: _t.VerifyType | None,
        cert: _t.CertType,
    ) -> dict[str, Any]:
        """Merge the settings of a request with the environment's, when
        trusted, and then with the session's.
        """
        if self.trust_env:
            no_proxy = proxies.get("no_proxy") if proxies is not None else None
            env_proxies = get_environ_proxies(url, no_proxy=no_proxy)
            if proxies is not None:
                for scheme, proxy in env_proxies.items():
                    proxies.setdefault(scheme, proxy)

            # cURL's variable is honoured too
            if verify is True or verify is None:
                verify = (
                    os.environ.get("REQUESTS_CA_BUNDLE")
                    or os.environ.get("CURL_CA_BUNDLE")
                    or verify
                )

        return {
            "proxies": merge_setting(proxies, self.proxies),
            "stream": merge_setting(stream, self.stream),
            "verify": merge_setting(verify, self.verify),
            "cert": merge_setting(cert, self.cert),
        }

    def get_adapter(self, url: str) -> BaseAdapter:
        for prefix, adapter in self.adapters.items():
            if url.lower().startswith(prefix.lower()):
                return adapter
        raise InvalidSchema(f"No connection adapters were found for {url!r}")

    def close(self) -> None:
        for adapter in self.adapters.values():
            adapter.close()

    def mount(self, prefix: str, adapter: BaseAdapter) -> None:
        """Register an adapter for the URLs that start with ``prefix``; the
        adapters stay sorted by prefix length, longest first.
        """
        self.adapters[prefix] = adapter
        for key in [key for key in self.adapters if len(key) < len(prefix)]:
            self.adapters[key] = self.adapters.pop(key)

    def __getstate__(self) -> dict[str, Any]:
        return {attr: getattr(self, attr, None) for attr in self.__attrs__}

    def __setstate__(self, state: dict[str, Any]) -> None:
        for attr, value in state.items():
            setattr(self, attr, value)


def session() -> Session:
    # Deprecated since 1.0.0 in favour of Session; kept for old callers.
    return Session()
