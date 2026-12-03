import sys

import idna
import urllib3

from .compat import chardet


def _alias(name: str, alias: str) -> None:
    for mod in list(sys.modules):
        if mod == name or mod.startswith(f"{name}."):
            for path in {mod, mod.replace(name, alias)}:
                sys.modules[f"requests.packages.{path}"] = sys.modules[mod]


_alias("urllib3", "urllib3")
_alias("idna", "idna")
if chardet is not None:
    _alias(chardet.__name__, "chardet")
