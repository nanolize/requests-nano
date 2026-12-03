import json
import platform
import ssl
import sys
from typing import Any

import idna
import urllib3

from . import __version__ as requests_version

try:
    import charset_normalizer
except ImportError:
    charset_normalizer = None

try:
    import chardet
except ImportError:
    chardet = None

try:
    from urllib3.contrib import pyopenssl
except ImportError:
    pyopenssl = None
    OpenSSL = None
    cryptography = None
else:
    import cryptography
    import OpenSSL


def _implementation():
    """{'name': ..., 'version': ...} of the running Python implementation."""
    implementation = platform.python_implementation()

    if implementation == "CPython":
        implementation_version = platform.python_version()
    elif implementation == "PyPy":
        pypy = sys.pypy_version_info
        implementation_version = f"{pypy.major}.{pypy.minor}.{pypy.micro}"
        if sys.pypy_version_info.releaselevel != "final":
            implementation_version = "".join(
                [implementation_version, sys.pypy_version_info.releaselevel]
            )
    elif implementation == "Jython":
        implementation_version = platform.python_version()  # a guess
    elif implementation == "IronPython":
        implementation_version = platform.python_version()  # a guess
    else:
        implementation_version = "Unknown"

    return {"name": implementation, "version": implementation_version}


def info() -> dict[str, Any]:
    try:
        platform_info = {"system": platform.system(), "release": platform.release()}
    except OSError:
        platform_info = {"system": "Unknown", "release": "Unknown"}

    pyopenssl_info = {"version": None, "openssl_version": ""}
    if OpenSSL:
        pyopenssl_info = {
            "version": OpenSSL.__version__,
            "openssl_version": f"{OpenSSL.SSL.OPENSSL_VERSION_NUMBER:x}",
        }

    system_ssl = ssl.OPENSSL_VERSION_NUMBER
    return {
        "platform": platform_info,
        "implementation": _implementation(),
        "system_ssl": {"version": f"{system_ssl:x}" if system_ssl is not None else ""},
        "using_pyopenssl": pyopenssl is not None,
        "using_charset_normalizer": chardet is None,
        "pyOpenSSL": pyopenssl_info,
        "urllib3": {"version": urllib3.__version__},
        "chardet": {"version": chardet.__version__ if chardet else None},
        "charset_normalizer": {
            "version": charset_normalizer.__version__ if charset_normalizer else None
        },
        "cryptography": {"version": getattr(cryptography, "__version__", "")},
        "idna": {"version": getattr(idna, "__version__", "")},
        "requests": {"version": requests_version},
    }


def main():
    print(json.dumps(info(), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
