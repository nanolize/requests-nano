from __future__ import annotations

import codecs
import contextlib
import io
import os
import re
import socket
import struct
import sys
import tempfile
import warnings
import zipfile
from collections import OrderedDict
from collections.abc import Generator, Iterable
from typing import TYPE_CHECKING, Any, TypeVar, overload

from urllib3.util import make_headers, parse_url

from . import certs
from .__version__ import __version__
from ._internal_utils import (  # noqa: F401
    _HEADER_VALIDATORS_BYTE,
    _HEADER_VALIDATORS_STR,
    HEADER_VALIDATORS,
    to_native_string,
)
from ._types import SupportsItems as _SupportsItems
from .compat import (
    Mapping,
    bytes,
    getproxies,
    getproxies_environment,
    integer_types,
    is_urllib3_1,
    proxy_bypass,
    proxy_bypass_environment,
    quote,
    str,
    unquote,
    urlparse,
    urlunparse,
)
from .compat import parse_http_list as _parse_list_header
from .cookies import cookiejar_from_dict
from .exceptions import (
    FileModeWarning,
    InvalidHeader,
    InvalidURL,
    UnrewindableBodyError,
)
from .structures import CaseInsensitiveDict

if TYPE_CHECKING:
    from http.cookiejar import CookieJar
    from io import BufferedWriter

    from . import _types as _t
    from .models import PreparedRequest, Request, Response

NETRC_FILES = (".netrc", "_netrc")

DEFAULT_CA_BUNDLE_PATH: str = certs.where()

DEFAULT_PORTS = {"http": 80, "https": 443}

_KT = TypeVar("_KT")
_VT = TypeVar("_VT")

# urllib3's list, with ", " as the delimiter
DEFAULT_ACCEPT_ENCODING = ", ".join(
    re.split(r",\s*", make_headers(accept_encoding=True)["accept-encoding"])
)


if sys.platform == "win32":
    # A proxy_bypass for Windows that makes no DNS lookups.

    def proxy_bypass_registry(host: str) -> bool:
        try:
            import winreg
        except ImportError:
            return False

        try:
            internetSettings = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
            )
            # ProxyEnable is REG_SZ or REG_DWORD
            proxyEnable = int(winreg.QueryValueEx(internetSettings, "ProxyEnable")[0])
            proxyOverride = winreg.QueryValueEx(internetSettings, "ProxyOverride")[0]
        except (OSError, ValueError):
            return False
        if not proxyEnable or not proxyOverride:
            return False

        proxyOverride = proxyOverride.split(";")
        # Empty entries would match every host below.
        proxyOverride = filter(None, proxyOverride)
        for test in proxyOverride:
            if test == "<local>":
                if "." not in host:
                    return True
            test = test.replace(".", r"\.")
            test = test.replace("*", r".*")
            test = test.replace("?", r".")
            if re.match(test, host, re.I):
                return True
        return False

    def proxy_bypass(host: str) -> bool:  # noqa
        # The environment's proxy settings, when there are any, else the registry's.
        if getproxies_environment():
            return proxy_bypass_environment(host)
        else:
            return proxy_bypass_registry(host)


def dict_to_sequence(
    d: _t.SupportsItems[Any, Any] | Iterable[tuple[Any, Any]],
) -> Iterable[tuple[Any, Any]]:
    return d.items() if isinstance(d, _SupportsItems) else d


def super_len(o: Any) -> int:
    """Number of bytes still to be read from ``o``; 0 when it cannot be told."""
    total = None
    position = 0

    if not is_urllib3_1 and isinstance(o, str):
        # urllib3 2.x sends str as utf-8, where http.client used latin-1
        o = o.encode("utf-8")

    if hasattr(o, "__len__"):
        total = len(o)
    elif hasattr(o, "len"):
        total = o.len
    elif hasattr(o, "fileno"):
        try:
            fileno = o.fileno()
        except (io.UnsupportedOperation, AttributeError):
            # AttributeError: files from Tarfile.extractfile()
            pass
        else:
            total = os.fstat(fileno).st_size
            if "b" not in o.mode:
                warnings.warn(
                    "Requests has determined the content-length for this "
                    "request using the binary size of the file: however, the "
                    "file has been opened in text mode (i.e. without the 'b' "
                    "flag in the mode). This may lead to an incorrect "
                    "content-length. In Requests 3.0, support will be removed "
                    "for files in text mode.",
                    FileModeWarning,
                )

    if hasattr(o, "tell"):
        try:
            position = o.tell()
        except OSError:
            # A special file such as stdin: report nothing left, so that the
            # body is sent chunked.
            if total is not None:
                position = total
        else:
            if hasattr(o, "seek") and total is None:
                # StringIO and BytesIO: seek, but no usable fileno
                try:
                    o.seek(0, 2)
                    total = o.tell()
                    o.seek(position or 0)
                except OSError:
                    total = 0

    return max(0, (total or 0) - position)


def get_netrc_auth(
    url: _t.UriType, raise_errors: bool = False
) -> tuple[str, str] | None:
    if isinstance(url, bytes):
        url = url.decode("utf-8")

    netrc_file = os.environ.get("NETRC")
    if netrc_file is None:
        locations = [f"~/{name}" for name in NETRC_FILES]
    else:
        locations = [netrc_file]

    try:
        from netrc import NetrcParseError, netrc

        for path in map(os.path.expanduser, locations):
            if os.path.exists(path):
                break
        else:
            return None

        host = urlparse(url).hostname
        if host is None:
            return None

        try:
            entry = netrc(path).authenticators(host)
            if entry and any(entry):
                # (login, account, password): the account stands in for a missing login
                return (entry[0] or entry[1] or "", entry[2] or "")
        except (NetrcParseError, OSError):
            # An unreadable or malformed file only matters to raise_errors.
            if raise_errors:
                raise
    except (ImportError, AttributeError):
        pass
    return None


def guess_filename(obj: Any) -> str | None:
    name = getattr(obj, "name", None)
    if name and isinstance(name, (str, bytes)) and name[0] != "<" and name[-1] != ">":
        return os.path.basename(name)
    return None


def extract_zipped_paths(path: str) -> str:
    """Return ``path``, or, when it names a member of a zip archive, the path
    of a copy of that member extracted to a temporary file.
    """
    if os.path.exists(path):
        return path

    # The longest existing prefix is taken for the archive, the rest for the member.
    archive, member = os.path.split(path)
    while archive and not os.path.exists(archive):
        archive, prefix = os.path.split(archive)
        if not prefix:
            # split() no longer shortens the archive: stop instead of looping forever
            break
        member = f"{prefix}/{member}"

    if not zipfile.is_zipfile(archive):
        return path

    zip_file = zipfile.ZipFile(archive)
    if member not in zip_file.namelist():
        return path

    suffix = os.path.splitext(member.split("/")[-1])[-1]
    fd, extracted_path = tempfile.mkstemp(suffix=suffix)
    try:
        os.write(fd, zip_file.read(member))
    finally:
        os.close(fd)
    return extracted_path


@contextlib.contextmanager
def atomic_open(filename: str) -> Generator[BufferedWriter, None, None]:
    """Write through a temporary file that replaces ``filename`` on success."""
    fd, tmp_name = tempfile.mkstemp(dir=os.path.dirname(filename))
    try:
        with os.fdopen(fd, "wb") as handler:
            yield handler
        os.replace(tmp_name, filename)
    except BaseException:
        os.remove(tmp_name)
        raise


def _reject_non_pairs(value: Any) -> None:
    if isinstance(value, (str, bytes, bool, int)):
        raise ValueError("cannot encode objects that are not 2-tuples")


def from_key_val_list(
    value: Mapping[Any, Any] | Iterable[tuple[Any, Any]] | None,
) -> dict[Any, Any] | None:
    if value is None:
        return None
    _reject_non_pairs(value)
    return OrderedDict(value)


@overload
def to_key_val_list(value: None) -> None: ...
@overload
def to_key_val_list(
    value: _t.SupportsItems[_KT, _VT] | Iterable[tuple[_KT, _VT]],
) -> list[tuple[_KT, _VT]]: ...
def to_key_val_list(
    value: _t.SupportsItems[_KT, _VT] | Iterable[tuple[_KT, _VT]] | None,
) -> list[tuple[_KT, _VT]] | None:
    if value is None:
        return None
    _reject_non_pairs(value)
    return list(dict_to_sequence(value))


# Header parsing after werkzeug's (mitsuhiko/werkzeug, used with permission).
def parse_list_header(value: str) -> list[str]:
    """Split a comma-separated header whose elements may be quoted strings
    (RFC 2068 section 2); the quotes are removed.
    """
    return [
        unquote_header_value(item[1:-1]) if item[:1] == item[-1:] == '"' else item
        for item in _parse_list_header(value)
    ]


def parse_dict_header(value: str) -> dict[str, str | None]:
    """Parse a comma-separated header of ``key=value`` pairs (RFC 2068
    section 2); a key without a value maps to None.
    """
    result: dict[str, str | None] = {}
    for item in _parse_list_header(value):
        name, equals, content = item.partition("=")
        if not equals:
            result[item] = None
            continue
        if content[:1] == content[-1:] == '"':
            content = unquote_header_value(content[1:-1])
        result[name] = content
    return result


def unquote_header_value(value: str, is_filename: bool = False) -> str:
    # Unquotes the way browsers quote, not the way the RFC says.
    if value and value[0] == value[-1] == '"':
        value = value[1:-1]
        # A UNC filename keeps its leading double backslash.
        if not is_filename or value[:2] != "\\\\":
            return value.replace("\\\\", "\\").replace('\\"', '"')
    return value


def dict_from_cookiejar(cj: CookieJar) -> dict[str, str | None]:
    return {cookie.name: cookie.value for cookie in cj}


def add_dict_to_cookiejar(cj: CookieJar, cookie_dict: dict[str, str]) -> CookieJar:
    return cookiejar_from_dict(cookie_dict, cj)


def get_encodings_from_content(content: str) -> list[str]:
    warnings.warn(
        "In requests 3.0, get_encodings_from_content will be removed. For "
        "more information, please see the discussion on issue #2266. (This"
        " warning should only appear once.)",
        DeprecationWarning,
    )
    found: list[str] = []
    for pattern, flags in (
        (r'<meta.*?charset=["\']*(.+?)["\'>]', re.I),
        (r'<meta.*?content=["\']*;?charset=(.+?)["\'>]', re.I),
        (r'^<\?xml.*?encoding=["\']*(.+?)["\'>]', 0),
    ):
        found += re.findall(pattern, content, flags)
    return found


def _parse_content_type_header(header: str) -> tuple[str, dict[str, Any]]:
    content_type, *params = header.split(";")
    params_dict: dict[str, str | bool] = {}
    quotes = "\"' "
    for param in params:
        key, equals, value = param.strip().partition("=")
        if equals:
            params_dict[key.strip(quotes).lower()] = value.strip(quotes)
    return content_type.strip(), params_dict


def get_encoding_from_headers(headers: CaseInsensitiveDict[str]) -> str | None:
    content_type = headers.get("content-type")
    if not content_type:
        return None

    content_type, params = _parse_content_type_header(content_type)
    if "charset" in params:
        return params["charset"].strip("'\"")
    if "text" in content_type:
        return "ISO-8859-1"
    if "application/json" in content_type:
        # RFC 4627 makes UTF-8 the default
        return "utf-8"
    return None


def stream_decode_response_unicode(
    iterator: Iterable[bytes], r: Response
) -> Generator[str | bytes, None, None]:
    if r.encoding is None:
        yield from iterator
        return

    decoder = codecs.getincrementaldecoder(r.encoding)(errors="replace")
    for chunk in iterator:
        text = decoder.decode(chunk)
        if text:
            yield text
    text = decoder.decode(b"", final=True)
    if text:
        yield text


@overload
def iter_slices(
    string: bytes, slice_length: int | None
) -> Generator[bytes, None, None]: ...
@overload
def iter_slices(
    string: str, slice_length: int | None
) -> Generator[str, None, None]: ...
def iter_slices(
    string: bytes | str, slice_length: int | None
) -> Generator[bytes | str, None, None]:
    if slice_length is None or slice_length <= 0:
        slice_length = len(string)
    for start in range(0, len(string), slice_length or 1):
        yield string[start : start + slice_length]


def get_unicode_from_response(r: Response) -> str | bytes | None:
    """The content decoded with the charset of the content-type header, with
    replacement characters where that fails.
    """
    warnings.warn(
        "In requests 3.0, get_unicode_from_response will be removed. For "
        "more information, please see the discussion on issue #2266. (This"
        " warning should only appear once.)",
        DeprecationWarning,
    )
    if r.content is None:
        return None

    encoding = get_encoding_from_headers(r.headers)
    if encoding:
        try:
            return str(r.content, encoding)
        except UnicodeError:
            pass
    try:
        return str(r.content, encoding or "utf-8", errors="replace")
    except TypeError:
        return r.content


# RFC 3986
UNRESERVED_SET = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz" + "0123456789-._~"
)


def unquote_unreserved(uri: str) -> str:
    """Decode the percent-escapes of unreserved characters and leave every
    other escape as it is.
    """
    first, *rest = uri.split("%")
    pieces = [first]
    for piece in rest:
        code = piece[:2]
        if len(code) == 2 and code.isalnum():
            try:
                char = chr(int(code, 16))
            except ValueError:
                raise InvalidURL(f"Invalid percent-escape sequence: '{code}'")
            if char in UNRESERVED_SET:
                pieces.append(char + piece[2:])
                continue
        pieces.append("%" + piece)
    return "".join(pieces)


def requote_uri(uri: str) -> str:
    """Quote ``uri`` consistently: illegal characters get escaped, while
    reserved and unreserved ones and existing escapes stay.
    """
    safe = "!#$&'()*+,/:;=?@[]~"
    try:
        return quote(unquote_unreserved(uri), safe=safe + "%")
    except InvalidURL:
        # A stray "%" that starts no valid escape is quoted with the rest.
        return quote(uri, safe=safe)


def _ipv4_to_int(address: str) -> int:
    return struct.unpack("=L", socket.inet_aton(address))[0]


def address_in_network(ip: str, net: str) -> bool:
    """Whether ``ip`` lies in ``net``, a subnet such as 192.168.1.0/24."""
    ipaddr = _ipv4_to_int(ip)
    netaddr, bits = net.split("/")
    netmask = _ipv4_to_int(dotted_netmask(int(bits)))
    return ipaddr & netmask == _ipv4_to_int(netaddr) & netmask


def dotted_netmask(mask: int) -> str:
    """24 -> 255.255.255.0"""
    bits = 0xFFFFFFFF ^ (1 << 32 - mask) - 1
    return socket.inet_ntoa(struct.pack(">I", bits))


def is_ipv4_address(string_ip: str) -> bool:
    try:
        socket.inet_aton(string_ip)
    except OSError:
        return False
    return True


def is_valid_cidr(string_network: str) -> bool:
    if string_network.count("/") != 1:
        return False
    address, mask = string_network.split("/")
    try:
        if not 1 <= int(mask) <= 32:
            return False
    except ValueError:
        return False
    return is_ipv4_address(address)


@contextlib.contextmanager
def set_environ(env_name: str, value: str | None) -> Generator[None, None, None]:
    """Set an environment variable for the duration of the block; None leaves
    the environment alone.
    """
    if value is None:
        yield
        return
    previous = os.environ.get(env_name)
    os.environ[env_name] = value
    try:
        yield
    finally:
        if previous is None:
            del os.environ[env_name]
        else:
            os.environ[env_name] = previous


def should_bypass_proxies(url: str, no_proxy: str | None) -> bool:
    no_proxy_arg = no_proxy
    if no_proxy is None:
        # lower case first, as curl and wget do
        no_proxy = os.environ.get("no_proxy") or os.environ.get("NO_PROXY")
    parsed = urlparse(url)
    hostname = parsed.hostname

    if hostname is None:
        # file:/// URLs, for one
        return True

    if no_proxy:
        entries = [entry for entry in no_proxy.replace(" ", "").split(",") if entry]

        if is_ipv4_address(hostname):
            for entry in entries:
                if is_valid_cidr(entry):
                    if address_in_network(hostname, entry):
                        return True
                elif hostname == entry:
                    return True
        else:
            names = [hostname]
            if parsed.port:
                names.append(f"{hostname}:{parsed.port}")
            for entry in entries:
                entry = entry.lstrip(".")
                if any(n == entry or n.endswith("." + entry) for n in names):
                    return True

    with set_environ("no_proxy", no_proxy_arg):
        try:
            bypass = proxy_bypass(hostname)
        except (TypeError, socket.gaierror):
            bypass = False
    return bool(bypass)


def get_environ_proxies(url: str, no_proxy: str | None = None) -> dict[str, str]:
    if should_bypass_proxies(url, no_proxy=no_proxy):
        return {}
    return getproxies()


def select_proxy(url: str, proxies: dict[str, str] | None) -> str | None:
    proxies = proxies or {}
    parts = urlparse(url)
    if parts.hostname is None:
        return proxies.get(parts.scheme, proxies.get("all"))

    for key in (
        f"{parts.scheme}://{parts.hostname}",
        parts.scheme,
        f"all://{parts.hostname}",
        "all",
    ):
        if key in proxies:
            return proxies[key]
    return None


def resolve_proxies(
    request: Request | PreparedRequest,
    proxies: dict[str, str] | None,
    trust_env: bool = True,
) -> dict[str, str]:
    """A copy of ``proxies`` with the environment's proxy for the scheme of the
    request added, unless trust_env is off or NO_PROXY covers the URL.
    """
    proxies = {} if proxies is None else proxies
    url = request.url
    scheme = urlparse(url).scheme
    no_proxy = proxies.get("no_proxy")
    resolved = proxies.copy()

    if trust_env and not should_bypass_proxies(url, no_proxy=no_proxy):
        environ_proxies = get_environ_proxies(url, no_proxy=no_proxy)
        proxy = environ_proxies.get(scheme, environ_proxies.get("all"))
        if proxy:
            resolved.setdefault(scheme, proxy)
    return resolved


def default_user_agent(name: str = "python-requests") -> str:
    return f"{name}/{__version__}"


def default_headers() -> CaseInsensitiveDict[str]:
    return CaseInsensitiveDict(
        {
            "User-Agent": default_user_agent(),
            "Accept-Encoding": DEFAULT_ACCEPT_ENCODING,
            "Accept": "*/*",
            "Connection": "keep-alive",
        }
    )


def parse_header_links(value: str) -> list[dict[str, str]]:
    """Parse a Link header, e.g. ``<http://.../front.jpeg>; rel=front;
    type="image/jpeg",<http://.../back.jpeg>; rel=back``, into one dictionary
    per link, with its ``url`` and parameters.
    """
    links: list[dict[str, str]] = []
    quotes = " '\""

    value = value.strip(quotes)
    if not value:
        return links

    for entry in re.split(", *<", value):
        url, _, params = entry.partition(";")
        link = {"url": url.strip("<> '\"")}
        for param in params.split(";"):
            try:
                key, content = param.split("=")
            except ValueError:
                break
            link[key.strip(quotes)] = content.strip(quotes)
        links.append(link)
    return links


def guess_json_utf(data: bytes) -> str | None:
    # JSON starts with two ASCII characters, so the encoding shows in a BOM
    # or in where the null bytes of the first four bytes are.
    sample = data[:4]
    if sample in (codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE):
        return "utf-32"
    if sample[:3] == codecs.BOM_UTF8:
        return "utf-8-sig"
    if sample[:2] in (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE):
        return "utf-16"
    nulls = sample.count(b"\x00")
    if nulls == 0:
        return "utf-8"
    if nulls == 2:
        if sample[::2] == b"\x00\x00":
            return "utf-16-be"
        if sample[1::2] == b"\x00\x00":
            return "utf-16-le"
    if nulls == 3:
        if sample[:3] == b"\x00\x00\x00":
            return "utf-32-be"
        if sample[1:] == b"\x00\x00\x00":
            return "utf-32-le"
    return None


def prepend_scheme_if_needed(url: str, new_scheme: str) -> str:
    """Give ``url`` the scheme ``new_scheme`` when it has none."""
    parsed = parse_url(url)
    netloc, path = parsed.netloc, parsed.path
    # Kept from the urlparse days: without a netloc the path is taken for it.
    if not netloc:
        netloc, path = path, netloc
    if parsed.auth:
        # parse_url's netloc leaves the auth out
        netloc = "@".join([parsed.auth, netloc])
    scheme = new_scheme if parsed.scheme is None else parsed.scheme
    return urlunparse(
        (scheme, netloc, "" if path is None else path, "", parsed.query, parsed.fragment)
    )


def get_auth_from_url(url: str) -> tuple[str, str]:
    parsed = urlparse(url)
    try:
        return (unquote(parsed.username), unquote(parsed.password))
    except (AttributeError, TypeError):
        # no username or no password
        return ("", "")


def check_header_validity(header: tuple[str | bytes, str | bytes]) -> None:
    """Raise InvalidHeader for a (name, value) with leading whitespace, a
    return character or, in the name, a colon.
    """
    name, value = header
    for index, (kind, part) in enumerate((("name", name), ("value", value))):
        if isinstance(part, str):
            validators = _HEADER_VALIDATORS_STR
        elif isinstance(part, bytes):
            validators = _HEADER_VALIDATORS_BYTE
        else:
            raise InvalidHeader(
                f"Header part ({part!r}) from {header} "
                f"must be of type str or bytes, not {type(part)}"
            )
        if not validators[index].match(part):
            raise InvalidHeader(
                f"Invalid leading whitespace, reserved character(s), or return "
                f"character(s) in header {kind}: {part!r}"
            )


def urldefragauth(url: str) -> str:
    """``url`` without its fragment and its authentication part."""
    parsed = urlparse(url)
    netloc, path = parsed.netloc, parsed.path
    # as in prepend_scheme_if_needed
    if not netloc:
        netloc, path = path, netloc
    return urlunparse(
        parsed._replace(netloc=netloc.rsplit("@", 1)[-1], path=path, fragment="")
    )


def rewind_body(prepared_request: PreparedRequest) -> None:
    """Seek the body back to the position recorded when it was prepared."""
    seek = getattr(prepared_request.body, "seek", None)
    position = prepared_request._body_position
    if seek is None or not isinstance(position, integer_types):
        raise UnrewindableBodyError("Unable to rewind request body for redirect.")
    try:
        seek(position)
    except OSError:
        raise UnrewindableBodyError(
            "An error occurred when rewinding request body for redirect."
        )
