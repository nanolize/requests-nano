# Names kept importable from here for older callers.
from __future__ import annotations

import importlib
import sys
from types import ModuleType
from typing import TYPE_CHECKING

from urllib3 import __version__ as urllib3_version

try:
    is_urllib3_1 = int(urllib3_version.split(".")[0]) == 1
except (TypeError, AttributeError):
    is_urllib3_1 = True


def _resolve_char_detection() -> ModuleType | None:
    for lib in ("chardet", "charset_normalizer"):
        try:
            return importlib.import_module(lib)
        except ImportError:
            pass
    return None


if TYPE_CHECKING:
    import chardet
else:
    chardet = _resolve_char_detection()

is_py2 = sys.version_info[0] == 2
is_py3 = sys.version_info[0] == 3

try:
    import simplejson as json

    has_simplejson = True
except ImportError:
    import json

    has_simplejson = False

if has_simplejson:
    from simplejson import JSONDecodeError
else:
    from json import JSONDecodeError

from collections import OrderedDict
from collections.abc import Callable, Mapping, MutableMapping
from http import cookiejar as cookielib
from http.cookies import Morsel
from io import StringIO
from urllib.parse import (
    quote,
    quote_plus,
    unquote,
    unquote_plus,
    urldefrag,
    urlencode,
    urljoin,
    urlparse,
    urlsplit,
    urlunparse,
)
from urllib.request import (
    getproxies,
    getproxies_environment,
    parse_http_list,
    proxy_bypass,
    proxy_bypass_environment,
)

builtin_str = str
str = str
bytes = bytes
basestring = (str, bytes)
numeric_types = (int, float)
integer_types = (int,)
