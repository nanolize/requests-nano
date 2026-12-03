from __future__ import annotations

import hashlib
import os
import re
import threading
import time
import warnings
from base64 import b64encode
from typing import TYPE_CHECKING, Any, overload

from ._internal_utils import to_native_string
from .compat import basestring, str, urlparse
from .cookies import extract_cookies_to_jar
from .utils import parse_dict_header

if TYPE_CHECKING:
    from .models import PreparedRequest, Response

CONTENT_TYPE_FORM_URLENCODED = "application/x-www-form-urlencoded"
CONTENT_TYPE_MULTI_PART = "multipart/form-data"

# Digest algorithm -> hashlib constructor
_DIGEST_HASHES = {
    "MD5": "md5",
    "MD5-SESS": "md5",
    "SHA": "sha1",
    "SHA-256": "sha256",
    "SHA-512": "sha512",
}


def _basic_auth_str(username: bytes | str, password: bytes | str) -> str:
    # Values that are neither str nor bytes (ints, say) still work until 3.0.0.
    if not isinstance(username, basestring):
        warnings.warn(
            "Non-string usernames will no longer be supported in Requests "
            f"3.0.0. Please convert the object you've passed in ({username!r}) to "
            "a string or bytes object in the near future to avoid "
            "problems.",
            category=DeprecationWarning,
        )
        username = str(username)
    if not isinstance(password, basestring):
        warnings.warn(
            "Non-string passwords will no longer be supported in Requests "
            f"3.0.0. Please convert the object you've passed in ({type(password)!r}) to "
            "a string or bytes object in the near future to avoid "
            "problems.",
            category=DeprecationWarning,
        )
        password = str(password)

    credentials = b":".join(
        part.encode("latin1") if isinstance(part, str) else part
        for part in (username, password)
    )
    return "Basic " + to_native_string(b64encode(credentials).strip())


class AuthBase:
    def __call__(self, r: PreparedRequest) -> PreparedRequest:
        raise NotImplementedError("Auth hooks must be callable.")


def _same_credentials(auth: Any, other: object) -> bool:
    return all(
        getattr(auth, name) == getattr(other, name, None)
        for name in ("username", "password")
    )


class HTTPBasicAuth(AuthBase):
    username: bytes | str
    password: bytes | str

    @overload
    def __init__(self, username: str, password: str) -> None: ...
    @overload
    def __init__(self, username: bytes, password: bytes) -> None: ...

    def __init__(self, username: bytes | str, password: bytes | str) -> None:
        self.username = username
        self.password = password

    def __eq__(self, other: object) -> bool:
        return _same_credentials(self, other)

    def __ne__(self, other: Any) -> bool:
        return not self == other

    def __call__(self, r: PreparedRequest) -> PreparedRequest:
        r.headers["Authorization"] = _basic_auth_str(self.username, self.password)
        return r


class HTTPProxyAuth(HTTPBasicAuth):
    def __call__(self, r: PreparedRequest) -> PreparedRequest:
        r.headers["Proxy-Authorization"] = _basic_auth_str(self.username, self.password)
        return r


class HTTPDigestAuth(AuthBase):
    # The challenge, nonce count, body position and 401 count are per thread.
    username: bytes | str
    password: bytes | str
    _thread_local: threading.local

    @overload
    def __init__(self, username: str, password: str) -> None: ...
    @overload
    def __init__(self, username: bytes, password: bytes) -> None: ...

    def __init__(self, username: bytes | str, password: bytes | str) -> None:
        self.username = username
        self.password = password
        self._thread_local = threading.local()

    def init_per_thread_state(self) -> None:
        state = self._thread_local
        if not hasattr(state, "init"):
            state.init = True
            state.last_nonce = ""
            state.nonce_count = 0
            state.chal = {}
            state.pos = None
            state.num_401_calls = None

    def build_digest_header(self, method: str, url: str) -> str | None:
        state = self._thread_local
        chal = state.chal
        realm = chal["realm"]
        nonce = chal["nonce"]
        qop = chal.get("qop")
        algorithm = chal.get("algorithm")
        opaque = chal.get("opaque")

        algorithm_name = "MD5" if algorithm is None else algorithm.upper()
        if algorithm_name not in _DIGEST_HASHES:
            return None

        def digest(text: str) -> str:
            hasher = getattr(hashlib, _DIGEST_HASHES[algorithm_name])
            return hasher(text.encode("utf-8"), usedforsecurity=False).hexdigest()

        parsed = urlparse(url)
        # the request-uri must not be empty
        path = parsed.path or "/"
        if parsed.query:
            path += f"?{parsed.query}"

        ha1 = digest(f"{self.username}:{realm}:{self.password}")
        ha2 = digest(f"{method}:{path}")

        if nonce == state.last_nonce:
            state.nonce_count += 1
        else:
            state.nonce_count = 1
        ncvalue = f"{state.nonce_count:08x}"
        seed = (
            str(state.nonce_count).encode("utf-8")
            + nonce.encode("utf-8")
            + time.ctime().encode("utf-8")
            + os.urandom(8)
        )
        cnonce = hashlib.sha1(seed, usedforsecurity=False).hexdigest()[:16]
        if algorithm_name == "MD5-SESS":
            ha1 = digest(f"{ha1}:{nonce}:{cnonce}")

        if not qop:
            response = digest(f"{ha1}:{nonce}:{ha2}")
        elif qop == "auth" or "auth" in qop.split(","):
            response = digest(f"{ha1}:{nonce}:{ncvalue}:{cnonce}:auth:{ha2}")
        else:
            # auth-int is not supported
            return None

        state.last_nonce = nonce

        header = (
            f'username="{self.username}", realm="{realm}", nonce="{nonce}", '
            f'uri="{path}", response="{response}"'
        )
        if opaque:
            header += f', opaque="{opaque}"'
        if algorithm:
            header += f', algorithm="{algorithm}"'
        if qop:
            header += f', qop="auth", nc={ncvalue}, cnonce="{cnonce}"'
        return f"Digest {header}"

    def handle_redirect(self, r: Response, **kwargs: Any) -> None:
        if r.is_redirect:
            self._thread_local.num_401_calls = 1

    def handle_401(self, r: Response, **kwargs: Any) -> Response:
        state = self._thread_local
        if not 400 <= r.status_code < 500:
            state.num_401_calls = 1
            return r

        if state.pos is not None:
            # the body is sent again from where it started
            seek = getattr(r.request.body, "seek", None)
            if seek is not None:
                seek(state.pos)
        challenge = r.headers.get("www-authenticate", "")

        if "digest" in challenge.lower() and state.num_401_calls < 2:
            state.num_401_calls += 1
            state.chal = parse_dict_header(
                re.sub(r"digest ", "", challenge, count=1, flags=re.IGNORECASE)
            )

            # Reading the content frees the connection for the retry.
            r.content
            r.close()
            prep = r.request.copy()
            extract_cookies_to_jar(prep._cookies, r.request, r.raw)
            prep.prepare_cookies(prep._cookies)

            authorization = self.build_digest_header(prep.method, prep.url)
            if authorization:
                prep.headers["Authorization"] = authorization
            retried = r.connection.send(prep, **kwargs)
            retried.history.append(r)
            retried.request = prep
            return retried

        state.num_401_calls = 1
        return r

    def __call__(self, r: PreparedRequest) -> PreparedRequest:
        self.init_per_thread_state()
        state = self._thread_local
        # With a nonce from an earlier challenge the 401 round trip is skipped.
        if state.last_nonce:
            authorization = self.build_digest_header(r.method, r.url)
            if authorization:
                r.headers["Authorization"] = authorization
        # None also clears the position a previous request's body left.
        tell = getattr(r.body, "tell", None)
        state.pos = None if tell is None else tell()
        r.register_hook("response", self.handle_401)
        r.register_hook("response", self.handle_redirect)
        state.num_401_calls = 1
        return r

    def __eq__(self, other: object) -> bool:
        return _same_credentials(self, other)

    def __ne__(self, other: Any) -> bool:
        return not self == other
