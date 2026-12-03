from __future__ import annotations

import datetime

# Imported now: an implicit import inside a thread can fail when the standard
# library is in a zip file (issue 3578).
import encodings.idna  # noqa: F401
from collections.abc import Callable, Generator, Iterable, Iterator, Mapping
from io import UnsupportedOperation
from typing import TYPE_CHECKING, Any, Literal, overload

from urllib3.exceptions import (
    DecodeError,
    LocationParseError,
    ProtocolError,
    ReadTimeoutError,
    SSLError,
)
from urllib3.fields import RequestField
from urllib3.filepost import encode_multipart_formdata
from urllib3.util import parse_url

from . import _types as _t
from ._internal_utils import to_native_string, unicode_is_ascii
from .auth import HTTPBasicAuth
from .compat import (
    JSONDecodeError,
    basestring,
    builtin_str,
    chardet,
    cookielib,
    urlencode,
    urlsplit,
    urlunparse,
)
from .compat import json as complexjson
from .cookies import _copy_cookie_jar, cookiejar_from_dict, get_cookie_header
from .exceptions import (
    ChunkedEncodingError,
    ConnectionError,
    ContentDecodingError,
    HTTPError,
    InvalidJSONError,
    InvalidURL,
    MissingSchema,
    StreamConsumedError,
)
from .exceptions import JSONDecodeError as RequestsJSONDecodeError
from .exceptions import SSLError as RequestsSSLError
from .hooks import default_hooks
from .status_codes import codes
from .structures import CaseInsensitiveDict
from .utils import (
    check_header_validity,
    get_auth_from_url,
    guess_filename,
    guess_json_utf,
    iter_slices,
    parse_header_links,
    requote_uri,
    stream_decode_response_unicode,
    super_len,
    to_key_val_list,
)

if TYPE_CHECKING:
    from http.cookiejar import CookieJar

    from typing_extensions import Self

    from .adapters import HTTPAdapter
    from .cookies import RequestsCookieJar

# The statuses of redirects that are followed automatically.
REDIRECT_STATI: tuple[int, ...] = (
    codes.moved,
    codes.found,
    codes.other,
    codes.temporary_redirect,
    codes.permanent_redirect,
)

DEFAULT_REDIRECT_LIMIT: int = 30
CONTENT_CHUNK_SIZE: int = 10 * 1024
ITER_CHUNK_SIZE: int = 512


def _utf8(value: Any) -> Any:
    return value.encode("utf-8") if isinstance(value, str) else value


def _as_values(value: Any) -> Any:
    if isinstance(value, basestring) or not hasattr(value, "__iter__"):
        return [value]
    return value


class RequestEncodingMixin:
    url: str | None

    @property
    def path_url(self) -> str:
        parts = urlsplit(self.url)
        path = parts.path or "/"
        return f"{path}?{parts.query}" if parts.query else path

    @overload
    @staticmethod
    def _encode_params(data: str) -> str: ...

    @overload
    @staticmethod
    def _encode_params(data: bytes) -> bytes: ...

    @overload
    @staticmethod
    def _encode_params(
        data: _t.SupportsRead[str | bytes],
    ) -> _t.SupportsRead[str | bytes]: ...

    @overload
    @staticmethod
    def _encode_params(data: _t.KVDataType) -> str: ...

    @staticmethod
    def _encode_params(
        data: _t.EncodableDataType,
    ) -> str | bytes | _t.SupportsRead[str | bytes]:
        """Form-encode a mapping or an iterable of pairs; strings, readable
        objects and anything not iterable come back unchanged.
        """
        if (
            isinstance(data, (str, bytes))
            or _t.has_read(data)
            or not hasattr(data, "__iter__")
        ):
            return data
        pairs = [
            (_utf8(key), _utf8(value))
            for key, values in to_key_val_list(data)
            for value in _as_values(values)
            if value is not None
        ]
        return urlencode(pairs, doseq=True)

    @staticmethod
    def _encode_files(
        files: _t.FilesType, data: _t.RawDataType | None
    ) -> tuple[bytes, str]:
        """Build a multipart/form-data body and its content type.

        A file is a file object or content, or a tuple of 2 to 4 items:
        (filename, fileobj, content_type, custom_headers).
        """
        if not files:
            raise ValueError("Files must be provided.")
        if isinstance(data, basestring):
            raise ValueError("Data must not be a string.")

        fields = to_key_val_list(data or {})
        files = to_key_val_list(files or {})
        parts: list[RequestField | tuple[str, bytes]] = []

        for name, values in fields:
            for value in _as_values(values):
                if value is not None:
                    if not isinstance(value, bytes):
                        value = str(value).encode("utf-8")
                    if isinstance(name, bytes):
                        name = name.decode("utf-8")
                    parts.append((name, value))

        for name, spec in files:
            if not isinstance(spec, (tuple, list)):
                spec = (guess_filename(spec) or name, spec)
            if len(spec) == 2:
                spec = (*spec, None, None)
            elif len(spec) == 3:
                spec = (*spec, None)
            filename, content, content_type, headers = spec

            if content is None:
                continue
            if not isinstance(content, (str, bytes, bytearray)) and _t.has_read(content):
                content = content.read()

            field = RequestField(
                name=name, data=content, filename=filename, headers=headers
            )
            field.make_multipart(content_type=content_type)
            parts.append(field)

        return encode_multipart_formdata(parts)


class RequestHooksMixin:
    hooks: dict[str, list[_t.HookType]]

    def register_hook(
        self, event: str, hook: Iterable[_t.HookType] | _t.HookType
    ) -> None:
        if event not in self.hooks:
            raise ValueError(f'Unsupported event specified, with event name "{event}"')

        if callable(hook):
            self.hooks[event].append(hook)
        elif hasattr(hook, "__iter__"):
            self.hooks[event].extend(h for h in hook if callable(h))

    def deregister_hook(self, event: str, hook: _t.HookType) -> bool:
        """Remove a registered hook; False when it was not registered."""
        try:
            self.hooks[event].remove(hook)
        except ValueError:
            return False
        return True


class Request(RequestHooksMixin):
    """What a user asks to send; ``prepare()`` or ``Session.prepare_request``
    turns it into a PreparedRequest.
    """

    hooks: dict[str, list[_t.HookType]]
    method: str | None
    url: _t.UriType | None
    headers: Mapping[str, str | bytes]
    files: _t.FilesType
    data: _t.DataType
    json: _t.JsonType
    params: _t.ParamsType
    auth: _t.AuthType
    cookies: RequestsCookieJar | CookieJar | dict[str, str] | None

    def __init__(
        self,
        method: str | None = None,
        url: _t.UriType | None = None,
        headers: _t.HeadersType = None,
        files: _t.FilesType = None,
        data: _t.DataType = None,
        params: _t.ParamsType = None,
        auth: _t.AuthType = None,
        cookies: RequestsCookieJar | CookieJar | dict[str, str] | None = None,
        hooks: _t.HooksInputType | None = None,
        json: _t.JsonType = None,
    ) -> None:
        self.hooks = default_hooks()
        for event, hook in list(({} if hooks is None else hooks).items()):
            self.register_hook(event=event, hook=hook)

        self.method = method
        self.url = url
        self.headers = {} if headers is None else headers
        self.files = [] if files is None else files
        self.data = [] if data is None else data
        self.json = json
        self.params = {} if params is None else params
        self.auth = auth
        self.cookies = cookies

    def __repr__(self) -> str:
        return f"<Request [{self.method}]>"

    def prepare(self) -> PreparedRequest:
        p = PreparedRequest()
        p.prepare(
            self.method,
            self.url,
            self.headers,
            self.files,
            self.data,
            self.params,
            self.auth,
            self.cookies,
            self.hooks,
            self.json,
        )
        return p


class PreparedRequest(RequestEncodingMixin, RequestHooksMixin):
    """The request as it goes to the server; every attribute may be changed.
    Made from a Request rather than by hand.
    """

    method: str | None
    url: str | None
    headers: CaseInsensitiveDict[str | bytes]
    # the jar the Cookie header was made from, set by prepare_cookies
    _cookies: RequestsCookieJar | CookieJar | None
    body: _t.BodyType
    hooks: dict[str, list[_t.HookType]]
    # Where a readable body stood when it was prepared; an object() when
    # tell() failed, which rewind_body refuses.
    _body_position: int | object | None

    def __init__(self) -> None:
        self.method = None
        self.url = None
        self.headers = None  # type: ignore[assignment]
        self._cookies = None
        self.body = None
        self.hooks = default_hooks()
        self._body_position = None

    def prepare(
        self,
        method: str | None = None,
        url: _t.UriType | None = None,
        headers: Mapping[str, str | bytes] | None = None,
        files: _t.FilesType = None,
        data: _t.DataType = None,
        params: _t.ParamsType = None,
        auth: _t.AuthType = None,
        cookies: RequestsCookieJar | CookieJar | dict[str, str] | None = None,
        hooks: _t.HooksInputType | None = None,
        json: _t.JsonType = None,
    ) -> None:
        self.prepare_method(method)
        self.prepare_url(url, params)
        self.prepare_headers(headers)
        self.prepare_cookies(cookies)
        self.prepare_body(data, files, json)
        # Auth sees the complete request (OAuth signs it), and may itself
        # register hooks, so the hooks come last.
        self.prepare_auth(auth, url)
        self.prepare_hooks(hooks)

    def __repr__(self) -> str:
        return f"<PreparedRequest [{self.method}]>"

    def copy(self) -> PreparedRequest:
        p = PreparedRequest()
        p.method = self.method
        p.url = self.url
        p.headers = None if self.headers is None else self.headers.copy()
        p._cookies = _copy_cookie_jar(self._cookies)
        p.body = self.body
        p.hooks = self.hooks
        p._body_position = self._body_position
        return p

    def prepare_method(self, method: str | None) -> None:
        self.method = method
        if method is not None:
            self.method = to_native_string(method.upper())

    @staticmethod
    def _get_idna_encoded_host(host: str) -> str:
        import idna

        try:
            return idna.encode(host, uts46=True).decode("utf-8")
        except idna.IDNAError:
            raise UnicodeError

    def prepare_url(
        self,
        url: _t.UriType,
        params: _t.ParamsType,
    ) -> None:
        # str() on bytes would keep the b'' around the URL.
        url = url.decode("utf8") if isinstance(url, bytes) else str(url)
        url = url.lstrip()

        # Schemes other than http(s), such as mailto and data, pass untouched:
        # parse_url only knows RFC 3986.
        if ":" in url and not url.lower().startswith("http"):
            self.url = url
            return

        try:
            scheme, auth, host, port, path, query, fragment = parse_url(url)
        except LocationParseError as e:
            raise InvalidURL(*e.args)

        if not scheme:
            raise MissingSchema(
                f"Invalid URL {url!r}: No scheme supplied. "
                f"Perhaps you meant https://{url}?"
            )
        if not host:
            raise InvalidURL(f"Invalid URL {url!r}: No host supplied")

        # A host with non-ASCII characters is IDNA-encoded; an ASCII one must
        # not start with a wildcard or a dot.
        if not unicode_is_ascii(host):
            try:
                host = self._get_idna_encoded_host(host)
            except UnicodeError:
                raise InvalidURL("URL has an invalid label.")
        elif host.startswith(("*", ".")):
            raise InvalidURL("URL has an invalid label.")

        netloc = f"{auth}@{host}" if auth else host
        if port:
            netloc += f":{port}"

        if isinstance(params, (str, bytes)):
            params = to_native_string(params)
        encoded = "" if params is None else self._encode_params(params)
        if encoded:
            query = f"{query}&{encoded}" if query else encoded

        self.url = requote_uri(
            urlunparse((scheme, netloc, path or "/", "", query, fragment))
        )

    def prepare_headers(self, headers: Mapping[str, str | bytes] | None) -> None:
        self.headers = CaseInsensitiveDict()
        if headers:
            for header in headers.items():
                check_header_validity(header)
                self.headers[to_native_string(header[0])] = header[1]

    def prepare_body(
        self, data: _t.DataType, files: _t.FilesType, json: _t.JsonType = None
    ) -> None:
        body = None
        content_type = None

        if not data and json is not None:
            content_type = "application/json"
            try:
                body = complexjson.dumps(json, allow_nan=False)
            except ValueError as ve:
                raise InvalidJSONError(ve, request=self)
            if not isinstance(body, bytes):
                body = body.encode("utf-8")

        # hasattr: objects that proxy the attributes of what they wrap
        is_stream = (
            isinstance(data, Iterable) or hasattr(data, "__iter__")
        ) and not isinstance(data, (str, bytes, list, tuple, Mapping))

        if is_stream:
            try:
                length = super_len(data)
            except (TypeError, AttributeError, UnsupportedOperation):
                length = None

            body = data

            if getattr(body, "tell", None) is not None:
                # for rewinding the body on a redirect
                try:
                    self._body_position = body.tell()
                except OSError:
                    self._body_position = object()

            if files:
                raise NotImplementedError(
                    "Streamed bodies and files are mutually exclusive."
                )

            if length:
                self.headers["Content-Length"] = builtin_str(length)
            else:
                self.headers["Transfer-Encoding"] = "chunked"
        else:
            if files:
                body, content_type = self._encode_files(files, data)
            elif data:
                body = self._encode_params(data)
                if isinstance(data, basestring) or _t.has_read(data):
                    content_type = None
                else:
                    content_type = "application/x-www-form-urlencoded"

            self.prepare_content_length(body)

            # A content type the caller set stays.
            if content_type and "content-type" not in self.headers:
                self.headers["Content-Type"] = content_type

        self.body = body

    def prepare_content_length(self, body: _t.BodyType) -> None:
        if body is not None:
            length = super_len(body)
            if length:
                # Without a length the body goes out chunked.
                self.headers["Content-Length"] = builtin_str(length)
        elif (
            self.method not in ("GET", "HEAD")
            and self.headers.get("Content-Length") is None
        ):
            # a method that may have a body, sent without one
            self.headers["Content-Length"] = "0"

    def prepare_auth(
        self,
        auth: _t.AuthType,
        url: _t.UriType = "",
    ) -> None:
        if auth is None:
            url_auth = get_auth_from_url(self.url)
            auth = url_auth if any(url_auth) else None

        if auth:
            if isinstance(auth, tuple) and len(auth) == 2:
                auth = HTTPBasicAuth(*auth)

            # The handler may return another request: take over its state.
            self.__dict__.update(auth(self).__dict__)
            self.prepare_content_length(self.body)

    def prepare_cookies(
        self, cookies: RequestsCookieJar | CookieJar | dict[str, str] | None
    ) -> None:
        """Set the Cookie header from the given cookies.

        cookielib does not replace a Cookie header that is there, so a second
        call changes nothing unless the header is removed first.
        """
        if isinstance(cookies, cookielib.CookieJar):
            self._cookies = cookies
        else:
            self._cookies = cookiejar_from_dict(cookies)

        cookie_header = get_cookie_header(self._cookies, self)
        if cookie_header is not None:
            self.headers["Cookie"] = cookie_header

    def prepare_hooks(self, hooks: _t.HooksInputType | None) -> None:
        hooks = hooks or {}
        for event in hooks:
            self.register_hook(event, hooks[event])


class Response:
    _content: bytes | Literal[False] | None
    _content_consumed: bool
    _next: PreparedRequest | None
    status_code: int
    headers: CaseInsensitiveDict[str]
    # the urllib3 response; reading it needs stream=True on the request
    raw: Any
    url: str
    # what ``text`` decodes with; None lets it guess
    encoding: str | None
    # the redirect responses that led here, oldest first
    history: list[Response]
    reason: str
    cookies: RequestsCookieJar
    # From sending the request to the end of the headers; reading the content
    # is not in it.
    elapsed: datetime.timedelta
    request: PreparedRequest
    connection: HTTPAdapter

    __attrs__: list[str] = [
        "_content",
        "status_code",
        "headers",
        "url",
        "history",
        "encoding",
        "reason",
        "cookies",
        "elapsed",
        "request",
    ]

    def __init__(self) -> None:
        self._content = False
        self._content_consumed = False
        self._next = None
        self.status_code = None  # type: ignore[assignment]
        self.headers = CaseInsensitiveDict()
        self.raw = None
        self.url = None  # type: ignore[assignment]
        self.encoding = None
        self.history = []
        self.reason = None  # type: ignore[assignment]
        self.cookies = cookiejar_from_dict({})
        self.elapsed = datetime.timedelta(0)
        self.request = None  # type: ignore[assignment]

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def __getstate__(self) -> dict[str, Any]:
        # The content is read first: the raw response is not pickled.
        if not self._content_consumed:
            self.content
        return {attr: getattr(self, attr, None) for attr in self.__attrs__}

    def __setstate__(self, state: dict[str, Any]) -> None:
        for name, value in state.items():
            setattr(self, name, value)
        self._content_consumed = True
        self.raw = None

    def __repr__(self) -> str:
        return f"<Response [{self.status_code}]>"

    def __bool__(self) -> bool:
        return self.ok

    def __nonzero__(self) -> bool:
        return self.ok

    def __iter__(self) -> Iterator[bytes]:
        return self.iter_content(128)

    @property
    def ok(self) -> bool:
        """False for a 4xx or 5xx status: not a test for 200."""
        try:
            self.raise_for_status()
        except HTTPError:
            return False
        return True

    @property
    def is_redirect(self) -> bool:
        return "location" in self.headers and self.status_code in REDIRECT_STATI

    @property
    def is_permanent_redirect(self) -> bool:
        return "location" in self.headers and self.status_code in (
            codes.moved_permanently,
            codes.permanent_redirect,
        )

    @property
    def next(self) -> PreparedRequest | None:
        """The request a redirect that was not followed leads to, if any."""
        return self._next

    @property
    def apparent_encoding(self) -> str | None:
        if chardet is None:
            return "utf-8"
        return chardet.detect(self.content)["encoding"]

    @overload
    def iter_content(
        self, chunk_size: int | None = 1, decode_unicode: Literal[False] = False
    ) -> Iterator[bytes]: ...
    @overload
    def iter_content(
        self, chunk_size: int | None = 1, *, decode_unicode: Literal[True]
    ) -> Iterator[str | bytes]: ...
    def iter_content(
        self, chunk_size: int | None = 1, decode_unicode: bool = False
    ) -> Iterator[str | bytes]:
        """Iterate over the content in chunks of ``chunk_size`` bytes read;
        decoding can make an item longer or shorter.

        With chunk_size None a streamed response yields the data as it
        arrives, and a response that was read yields one chunk. With
        decode_unicode the chunks are decoded with the encoding of the
        response, and stay bytes when it has none.
        """

        def generate() -> Generator[bytes, None, None]:
            if hasattr(self.raw, "stream"):
                try:
                    yield from self.raw.stream(chunk_size, decode_content=True)
                except ProtocolError as e:
                    raise ChunkedEncodingError(e)
                except DecodeError as e:
                    raise ContentDecodingError(e)
                except ReadTimeoutError as e:
                    raise ConnectionError(e)
                except SSLError as e:
                    raise RequestsSSLError(e)
            else:
                # a plain file-like object
                while chunk := self.raw.read(chunk_size):
                    yield chunk

            self._content_consumed = True

        if self._content_consumed and isinstance(self._content, bool):
            raise StreamConsumedError()
        if chunk_size is not None and not isinstance(chunk_size, int):
            raise TypeError(
                f"chunk_size must be an int, it is instead a {type(chunk_size)}."
            )

        if self._content_consumed:
            chunks = iter_slices(self._content, chunk_size)
        else:
            chunks = generate()
        if decode_unicode:
            chunks = stream_decode_response_unicode(chunks, self)
        return chunks

    @overload
    def iter_lines(
        self,
        chunk_size: int = ITER_CHUNK_SIZE,
        decode_unicode: Literal[False] = False,
        delimiter: bytes | None = None,
    ) -> Iterator[bytes]: ...
    @overload
    def iter_lines(
        self,
        chunk_size: int = ITER_CHUNK_SIZE,
        *,
        decode_unicode: Literal[True],
        delimiter: str | bytes | None = None,
    ) -> Iterator[str | bytes]: ...
    def iter_lines(
        self,
        chunk_size: int = ITER_CHUNK_SIZE,
        decode_unicode: bool = False,
        delimiter: str | bytes | None = None,
    ) -> Iterator[str | bytes]:
        """Iterate over the content one line at a time. Not reentrant safe."""
        pending: str | bytes | None = None

        for chunk in self.iter_content(
            chunk_size=chunk_size, decode_unicode=decode_unicode
        ):
            if pending is not None:
                chunk = pending + chunk

            lines = chunk.split(delimiter) if delimiter else chunk.splitlines()

            # A last line the chunk did not end waits for the next chunk.
            if lines and lines[-1] and chunk and lines[-1][-1] == chunk[-1]:
                pending = lines.pop()
            else:
                pending = None

            yield from lines

        if pending is not None:
            yield pending

    @property
    def content(self) -> bytes:
        if self._content is False:
            if self._content_consumed:
                raise RuntimeError("The content for this response was already consumed")

            if self.status_code == 0 or self.raw is None:
                self._content = None
            else:
                self._content = b"".join(self.iter_content(CONTENT_CHUNK_SIZE)) or b""

        self._content_consumed = True
        return self._content  # type: ignore[return-value]

    @property
    def text(self) -> str:
        """The content decoded with ``encoding``, which comes from the HTTP
        headers alone, or else with a guess of charset_normalizer or chardet.
        """
        if not self.content:
            return ""

        encoding = self.encoding
        if encoding is None:
            encoding = self.apparent_encoding

        try:
            return str(self.content, encoding or "utf-8", errors="replace")
        except (LookupError, TypeError):
            # an unknown encoding name, or one that is no string
            return str(self.content, errors="replace")

    def json(self, **kwargs: Any) -> Any:
        r"""Decode the content as JSON; \*\*kwargs go to ``json.loads``.

        :raises requests.exceptions.JSONDecodeError: the content is no valid JSON.
        """
        if not self.encoding and self.content and len(self.content) > 3:
            # RFC 4627: UTF-8, -16 or -32. A wrong detection falls through to
            # the guess that ``text`` makes.
            encoding = guess_json_utf(self.content)
            if encoding is not None:
                try:
                    return complexjson.loads(self.content.decode(encoding), **kwargs)
                except UnicodeDecodeError:
                    pass
                except JSONDecodeError as e:
                    raise RequestsJSONDecodeError(e.msg, e.doc, e.pos)

        try:
            return complexjson.loads(self.text, **kwargs)
        except JSONDecodeError as e:
            raise RequestsJSONDecodeError(e.msg, e.doc, e.pos)

    @property
    def links(self) -> dict[str, dict[str, str]]:
        """The links of the Link header, by their ``rel`` or else their ``url``."""
        resolved: dict[str, dict[str, str]] = {}
        header = self.headers.get("link")
        if header:
            for link in parse_header_links(header):
                key = link.get("rel") or link.get("url")
                if key is not None:
                    resolved[key] = link
        return resolved

    def raise_for_status(self) -> None:
        reason = self.reason
        if isinstance(reason, bytes):
            # Some servers localize the reason: utf-8 first, then iso-8859-1.
            try:
                reason = reason.decode("utf-8")
            except UnicodeDecodeError:
                reason = reason.decode("iso-8859-1")

        if 400 <= self.status_code < 500:
            kind = "Client"
        elif 500 <= self.status_code < 600:
            kind = "Server"
        else:
            return
        raise HTTPError(
            f"{self.status_code} {kind} Error: {reason} for url: {self.url}",
            response=self,
        )

    def close(self) -> None:
        """Release the connection to the pool; ``raw`` must not be used afterwards."""
        if not self._content_consumed:
            self.raw.close()

        release_conn = getattr(self.raw, "release_conn", None)
        if release_conn is not None:
            release_conn()
