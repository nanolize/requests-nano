# Copyright (c) 2017 by Kenneth Reitz. License: Apache 2.0, see LICENSE.
from __future__ import annotations

import warnings

import urllib3

from .exceptions import RequestsDependencyWarning

try:
    from charset_normalizer import __version__ as charset_normalizer_version
except ImportError:
    charset_normalizer_version = None

try:
    from chardet import __version__ as chardet_version
except ImportError:
    chardet_version = None


def _version_triple(version: str) -> tuple[int, int, int]:
    major, minor, patch = version.split(".")[:3]
    return int(major), int(minor), int(patch)


def check_compatibility(
    urllib3_version: str,
    chardet_version: str | None,
    charset_normalizer_version: str | None,
) -> None:
    """Assert the supported versions: urllib3 >= 1.21.1 and chardet >= 3.0.2,
    < 8.0.0 or else charset_normalizer >= 2.0.0, < 4.0.0; warn when there is
    neither of the two.
    """
    parts = urllib3_version.split(".")[:3]
    # a urllib3 installed from git
    assert parts != ["dev"]
    # urllib3 may give its version as 16.1
    if len(parts) == 2:
        parts.append("0")
    major, minor, _ = map(int, parts)
    assert major >= 1
    if major == 1:
        assert minor >= 21

    if chardet_version:
        assert (3, 0, 2) <= _version_triple(chardet_version) < (8, 0, 0)
    elif charset_normalizer_version:
        assert (2, 0, 0) <= _version_triple(charset_normalizer_version) < (4, 0, 0)
    else:
        warnings.warn(
            "Unable to find acceptable character detection dependency "
            "(chardet or charset_normalizer).",
            RequestsDependencyWarning,
        )


def _check_cryptography(cryptography_version: str) -> None:
    try:
        version = list(map(int, cryptography_version.split(".")))
    except ValueError:
        return

    if version < [1, 3, 4]:
        warnings.warn(
            f"Old version of cryptography ({version}) may cause slowdown.",
            RequestsDependencyWarning,
        )


try:
    check_compatibility(
        urllib3.__version__, chardet_version, charset_normalizer_version
    )
except (AssertionError, ValueError):
    warnings.warn(
        f"urllib3 ({urllib3.__version__}) or chardet "
        f"({chardet_version})/charset_normalizer ({charset_normalizer_version}) "
        "doesn't match a supported version!",
        RequestsDependencyWarning,
    )

# Without SNI in the standard library, or without ssl, urllib3 falls back on
# pyOpenSSL.
try:
    try:
        import ssl
    except ImportError:
        ssl = None

    if not getattr(ssl, "HAS_SNI", False):
        from urllib3.contrib import pyopenssl

        pyopenssl.inject_into_urllib3()

        from cryptography import __version__ as cryptography_version

        _check_cryptography(cryptography_version)
except ImportError:
    pass

from urllib3.exceptions import DependencyWarning

warnings.simplefilter("ignore", DependencyWarning)

import logging
from logging import NullHandler

from . import packages, utils
from .__version__ import (
    __author__,
    __author_email__,
    __build__,
    __cake__,
    __copyright__,
    __description__,
    __license__,
    __title__,
    __url__,
    __version__,
)
from .api import delete, get, head, options, patch, post, put, request
from .exceptions import (
    ConnectionError,
    ConnectTimeout,
    FileModeWarning,
    HTTPError,
    JSONDecodeError,
    ReadTimeout,
    RequestException,
    Timeout,
    TooManyRedirects,
    URLRequired,
)
from .models import PreparedRequest, Request, Response
from .sessions import Session, session
from .status_codes import codes

__all__ = (
    "ConnectionError",
    "ConnectTimeout",
    "HTTPError",
    "JSONDecodeError",
    "PreparedRequest",
    "ReadTimeout",
    "Request",
    "RequestException",
    "Response",
    "Session",
    "Timeout",
    "TooManyRedirects",
    "URLRequired",
    "codes",
    "delete",
    "get",
    "head",
    "options",
    "packages",
    "patch",
    "post",
    "put",
    "request",
    "session",
    "utils",
)

# No "No handler found" warnings for applications that do not configure logging.
logging.getLogger(__name__).addHandler(NullHandler())

# A FileModeWarning is a DeprecationWarning, which is ignored by default.
warnings.simplefilter("default", FileModeWarning, append=True)
