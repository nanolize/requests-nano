from __future__ import annotations

import os.path
import socket  # noqa: F401
import typing
import warnings
from typing import Any

from urllib3.exceptions import (
    ClosedPoolError,
    ConnectTimeoutError,
    LocationValueError,
    MaxRetryError,
    NewConnectionError,
    ProtocolError,
    ReadTimeoutError,
    ResponseError,
)
from urllib3.exceptions import HTTPError as _HTTPError
from urllib3.exceptions import InvalidHeader as _InvalidHeader
from urllib3.exceptions import ProxyError as _ProxyError
from urllib3.exceptions import SSLError as _SSLError
from urllib3.poolmanager import PoolManager, proxy_from_url
from urllib3.util import Timeout as TimeoutSauce
from urllib3.util import parse_url
from urllib3.util.retry import Retry

from .auth import _basic_auth_str
from .compat import basestring, urlparse
from .cookies import extract_cookies_to_jar
from .exceptions import (
    ConnectionError,
    ConnectTimeout,
    InvalidHeader,
    InvalidProxyURL,
    InvalidSchema,
    InvalidURL,
    ProxyError,
    ReadTimeout,
    RetryError,
    SSLError,
)
from .models import Response
from .structures import CaseInsensitiveDict
from .utils import (
    DEFAULT_CA_BUNDLE_PATH,
    get_auth_from_url,
    get_encoding_from_headers,
    prepend_scheme_if_needed,
    select_proxy,
    urldefragauth,
)

try:
    from urllib3.contrib.socks import SOCKSProxyManager
except ImportError:

    def SOCKSProxyManager(*args: Any, **kwargs: Any) -> None:
        raise InvalidSchema("Missing dependencies for SOCKS support.")


if typing.TYPE_CHECKING:
    from urllib3.connectionpool import HTTPConnectionPool
    from urllib3.poolmanager import PoolManager as _PoolManager

    from . import _types as _t
    from .models import PreparedRequest

DEFAULT_POOLBLOCK = False
DEFAULT_POOLSIZE = 10
DEFAULT_RETRIES = 0
DEFAULT_POOL_TIMEOUT = None


def _urllib3_request_context(
    request: PreparedRequest,
    verify: bool | str | None,
    client_cert: tuple[str, str] | str | None,
    poolmanager: PoolManager,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """(host parameters, TLS pool keyword arguments) of the pool key."""
    parsed = urlparse(request.url)
    host_params = {
        "scheme": parsed.scheme.lower(),
        "host": parsed.hostname,
        "port": parsed.port,
    }

    pool_kwargs: dict[str, Any] = {}
    if isinstance(verify, str):
        key = "ca_cert_dir" if os.path.isdir(verify) else "ca_certs"
        pool_kwargs[key] = verify
    pool_kwargs["cert_reqs"] = "CERT_NONE" if verify is False else "CERT_REQUIRED"
    if client_cert is not None:
        if isinstance(client_cert, tuple) and len(client_cert) == 2:
            pool_kwargs["cert_file"], pool_kwargs["key_file"] = client_cert
        else:
            # a single path that holds certificate and key
            pool_kwargs["cert_file"] = client_cert
    return host_params, pool_kwargs


def _checked_proxy(proxy: str) -> str:
    proxy = prepend_scheme_if_needed(proxy, "http")
    if not parse_url(proxy).host:
        raise InvalidProxyURL(
            "Please check proxy URL. It is malformed and could be missing the host."
        )
    return proxy


class BaseAdapter:
    def send(
        self,
        request: PreparedRequest,
        stream: bool = False,
        timeout: _t.TimeoutType = None,
        verify: _t.VerifyType = True,
        cert: _t.CertType = None,
        proxies: dict[str, str] | None = None,
    ) -> Response:
        raise NotImplementedError

    def close(self) -> None:
        raise NotImplementedError


class HTTPAdapter(BaseAdapter):
    """The adapter for HTTP and HTTPS, over urllib3. Its methods other than
    ``send`` and ``close`` are there for subclasses, not for user code.

    :param pool_connections: number of urllib3 connection pools to cache.
    :param pool_maxsize: number of connections a pool keeps.
    :param max_retries: retries of a connection; only failed DNS lookups,
        socket connections and connection timeouts are retried, never a
        request whose data reached the server. A urllib3 ``Retry`` gives
        finer control.
    :param pool_block: whether a pool blocks when it has no free connection.
    """

    __attrs__: list[str] = [
        "max_retries",
        "config",
        "_pool_connections",
        "_pool_maxsize",
        "_pool_block",
    ]

    max_retries: Retry
    config: dict[str, Any]
    # proxy URL -> its urllib3 ProxyManager
    proxy_manager: dict[str, Any]
    _pool_connections: int
    _pool_maxsize: int
    _pool_block: bool
    poolmanager: _PoolManager

    def __init__(
        self,
        pool_connections: int = DEFAULT_POOLSIZE,
        pool_maxsize: int = DEFAULT_POOLSIZE,
        max_retries: int | Retry = DEFAULT_RETRIES,
        pool_block: bool = DEFAULT_POOLBLOCK,
    ) -> None:
        # By default nothing is retried, reads least of all.
        self.max_retries = (
            Retry(0, read=False)
            if max_retries == DEFAULT_RETRIES
            else Retry.from_int(max_retries)
        )
        self.config = {}
        self.proxy_manager = {}

        super().__init__()

        self._pool_connections = pool_connections
        self._pool_maxsize = pool_maxsize
        self._pool_block = pool_block

        self.init_poolmanager(pool_connections, pool_maxsize, block=pool_block)

    def __getstate__(self) -> dict[str, Any]:
        return {attr: getattr(self, attr, None) for attr in self.__attrs__}

    def __setstate__(self, state: dict[str, Any]) -> None:
        # The pool managers hold lambdas and are not pickled: start afresh.
        self.proxy_manager = {}
        self.config = {}

        for attr, value in state.items():
            setattr(self, attr, value)

        self.init_poolmanager(
            self._pool_connections, self._pool_maxsize, block=self._pool_block
        )

    def init_poolmanager(
        self,
        connections: int,
        maxsize: int,
        block: bool = DEFAULT_POOLBLOCK,
        **pool_kwargs: Any,
    ) -> None:
        # kept for pickling
        self._pool_connections = connections
        self._pool_maxsize = maxsize
        self._pool_block = block

        self.poolmanager = PoolManager(
            num_pools=connections,
            maxsize=maxsize,
            block=block,
            **pool_kwargs,
        )

    def proxy_manager_for(self, proxy: str, **proxy_kwargs: Any) -> Any:
        """The urllib3 ProxyManager of a proxy URL, made on first use."""
        if proxy in self.proxy_manager:
            return self.proxy_manager[proxy]

        pool_settings = {
            "num_pools": self._pool_connections,
            "maxsize": self._pool_maxsize,
            "block": self._pool_block,
        }
        if proxy.lower().startswith("socks"):
            username, password = get_auth_from_url(proxy)
            manager = SOCKSProxyManager(
                proxy,
                username=username,
                password=password,
                **pool_settings,
                **proxy_kwargs,
            )
        else:
            manager = proxy_from_url(
                proxy,
                proxy_headers=self.proxy_headers(proxy),
                **pool_settings,
                **proxy_kwargs,
            )
        self.proxy_manager[proxy] = manager
        return manager

    def cert_verify(
        self, conn: Any, url: str, verify: _t.VerifyType, cert: _t.CertType
    ) -> None:
        """Set the verification and client certificate settings on a urllib3
        connection; ``verify`` and ``cert`` as for ``send``.
        """
        if url.lower().startswith("https") and verify:
            cert_loc = verify if verify is not True else None
            if not cert_loc:
                cert_loc = DEFAULT_CA_BUNDLE_PATH

            if not cert_loc or not os.path.exists(cert_loc):
                raise OSError(
                    f"Could not find a suitable TLS CA certificate bundle, "
                    f"invalid path: {cert_loc}"
                )

            conn.cert_reqs = "CERT_REQUIRED"
            if os.path.isdir(cert_loc):
                conn.ca_cert_dir = cert_loc
            else:
                conn.ca_certs = cert_loc
        else:
            conn.cert_reqs = "CERT_NONE"
            conn.ca_certs = None
            conn.ca_cert_dir = None

        if cert:
            if isinstance(cert, basestring):
                conn.cert_file = cert
                conn.key_file = None
            else:
                conn.cert_file = cert[0]
                conn.key_file = cert[1]
            if conn.cert_file and not os.path.exists(conn.cert_file):
                raise OSError(
                    f"Could not find the TLS certificate file, "
                    f"invalid path: {conn.cert_file}"
                )
            if conn.key_file and not os.path.exists(conn.key_file):
                raise OSError(
                    f"Could not find the TLS key file, invalid path: {conn.key_file}"
                )

    def build_response(self, req: PreparedRequest, resp: Any) -> Response:
        response = Response()

        response.status_code = getattr(resp, "status", None)
        response.headers = CaseInsensitiveDict(getattr(resp, "headers", {}))
        response.encoding = get_encoding_from_headers(response.headers)
        response.raw = resp
        response.reason = response.raw.reason

        if isinstance(req.url, bytes):
            response.url = req.url.decode("utf-8")
        else:
            response.url = req.url

        extract_cookies_to_jar(response.cookies, req, resp)

        response.request = req
        response.connection = self

        return response

    def build_connection_pool_key_attributes(
        self, request: PreparedRequest, verify: _t.VerifyType, cert: _t.CertType = None
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """The parts of the urllib3 pool key that select a connection: a
        dictionary of host parameters (scheme, host, port) and one of TLS
        settings. A subclass may override this to change them, a custom
        ``ssl_context`` among them.

        The TLS settings hold ``cert_reqs``, CERT_NONE when ``verify`` is
        False; ``ca_certs``, or ``ca_cert_dir`` for a directory, when
        ``verify`` is a path; and ``cert_file``, with ``key_file`` when
        ``cert`` is a pair, for a client certificate.
        """
        return _urllib3_request_context(request, verify, cert, self.poolmanager)

    def get_connection_with_tls_context(
        self,
        request: PreparedRequest,
        verify: _t.VerifyType,
        proxies: dict[str, str] | None = None,
        cert: _t.CertType = None,
    ) -> HTTPConnectionPool:
        """The urllib3 connection pool for a request and its TLS settings,
        through a proxy when one applies.
        """
        proxy = select_proxy(request.url, proxies)
        try:
            host_params, pool_kwargs = self.build_connection_pool_key_attributes(
                request,
                verify,
                cert,
            )
        except ValueError as e:
            raise InvalidURL(e, request=request)
        manager = self.proxy_manager_for(_checked_proxy(proxy)) if proxy else self.poolmanager
        return manager.connection_from_host(**host_params, pool_kwargs=pool_kwargs)

    def get_connection(
        self, url: str, proxies: dict[str, str] | None = None
    ) -> HTTPConnectionPool:
        """Deprecated: subclasses move to ``get_connection_with_tls_context``."""
        warnings.warn(
            "`get_connection` has been deprecated in favor of "
            "`get_connection_with_tls_context`. Custom HTTPAdapter subclasses "
            "will need to migrate for Requests>=2.32.2. Please see "
            "https://github.com/psf/requests/pull/6710 for more details.",
            DeprecationWarning,
        )
        proxy = select_proxy(url, proxies)
        if proxy:
            return self.proxy_manager_for(_checked_proxy(proxy)).connection_from_url(url)
        # geturl() lower-cases the scheme, and nothing else
        return self.poolmanager.connection_from_url(urlparse(url).geturl())

    def close(self) -> None:
        """Close the pooled connections, those of the proxies too."""
        self.poolmanager.clear()
        for proxy in self.proxy_manager.values():
            proxy.clear()

    def request_url(
        self, request: PreparedRequest, proxies: dict[str, str] | None
    ) -> str:
        """The URL for the request line: the path, or the whole URL when the
        request goes through an HTTP proxy without a tunnel.
        """
        proxy = select_proxy(request.url, proxies)
        if (
            proxy
            and urlparse(request.url).scheme != "https"
            and not urlparse(proxy).scheme.lower().startswith("socks")
        ):
            return urldefragauth(request.url)
        return request.path_url

    def add_headers(self, request: PreparedRequest, **kwargs: Any) -> None:
        """Does nothing; a subclass may add headers here. ``kwargs`` are the
        keyword arguments of ``send``.
        """

    def proxy_headers(self, proxy: str) -> dict[str, str]:
        """The headers for the proxy itself, which urllib3 keeps out of a
        tunnelled request.
        """
        headers: dict[str, str] = {}
        username, password = get_auth_from_url(proxy)
        if username:
            headers["Proxy-Authorization"] = _basic_auth_str(username, password)
        return headers

    def send(
        self,
        request: PreparedRequest,
        stream: bool = False,
        timeout: _t.TimeoutType = None,
        verify: _t.VerifyType = True,
        cert: _t.CertType = None,
        proxies: dict[str, str] | None = None,
    ) -> Response:
        """Send a prepared request and return its response.

        :param timeout: seconds to wait for the server to send data, a
            (connect timeout, read timeout) tuple or a urllib3 Timeout.
        :param verify: whether to verify the TLS certificate of the server,
            or the path of a CA bundle.
        :param cert: path of a client certificate file, or a (cert, key) pair.
        """
        try:
            conn = self.get_connection_with_tls_context(
                request, verify, proxies=proxies, cert=cert
            )
        except LocationValueError as e:
            raise InvalidURL(e, request=request)

        self.cert_verify(conn, request.url, verify, cert)
        url = self.request_url(request, proxies)
        self.add_headers(
            request,
            stream=stream,
            timeout=timeout,
            verify=verify,
            cert=cert,
            proxies=proxies,
        )

        chunked = not (request.body is None or "Content-Length" in request.headers)

        if isinstance(timeout, tuple):
            try:
                connect, read = timeout
                timeout = TimeoutSauce(connect=connect, read=read)
            except ValueError:
                raise ValueError(
                    f"Invalid timeout {timeout}. Pass a (connect, read) timeout tuple, "
                    f"or a single float to set both timeouts to the same value."
                )
        elif not isinstance(timeout, TimeoutSauce):
            timeout = TimeoutSauce(connect=timeout, read=timeout)

        try:
            resp = conn.urlopen(
                method=request.method,
                url=url,
                body=request.body,
                headers=request.headers,
                redirect=False,
                assert_same_host=False,
                preload_content=False,
                decode_content=False,
                retries=self.max_retries,
                timeout=timeout,
                chunked=chunked,
            )

        except (ProtocolError, OSError, ClosedPoolError) as e:
            raise ConnectionError(e, request=request)

        except MaxRetryError as e:
            reason = e.reason
            # In urllib3 1.x a NewConnectionError is a ConnectTimeoutError too (issue 2811).
            if isinstance(reason, ConnectTimeoutError) and not isinstance(
                reason, NewConnectionError
            ):
                raise ConnectTimeout(e, request=request)
            for urllib3_error, error in (
                (ResponseError, RetryError),
                (_ProxyError, ProxyError),
                (_SSLError, SSLError),
            ):
                if isinstance(reason, urllib3_error):
                    raise error(e, request=request)
            raise ConnectionError(e, request=request)

        except _ProxyError as e:
            raise ProxyError(e)

        except (_SSLError, _HTTPError) as e:
            for urllib3_error, error in (
                (_SSLError, SSLError),
                (ReadTimeoutError, ReadTimeout),
                (_InvalidHeader, InvalidHeader),
            ):
                if isinstance(e, urllib3_error):
                    raise error(e, request=request)
            raise

        return self.build_response(request, resp)
