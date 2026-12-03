"""Scripts of older callers that import a dependency below requests.packages.

Each script is written to tmp_path and run with runpy, as a user would run it:
the import statements are the ones older callers wrote.
"""

import runpy
import sys

import idna
import idna.core
import pytest
import urllib3
import urllib3.exceptions
import urllib3.poolmanager
import urllib3.util.retry

import requests


def run_script(tmp_path, source):
    script = tmp_path / "legacy_caller.py"
    script.write_text(source, encoding="utf-8", newline="\n")
    return runpy.run_path(str(script), run_name="legacy_caller")


def test_script_imports_the_three_packages_by_the_packages_name(tmp_path):
    ran = run_script(
        tmp_path,
        "import requests.packages.urllib3 as aliased_urllib3\n"
        "import requests.packages.idna as aliased_idna\n"
        "import requests.packages.chardet as aliased_chardet\n",
    )
    assert ran["aliased_urllib3"] is urllib3
    assert ran["aliased_idna"] is idna
    assert ran["aliased_chardet"] is requests.packages.chardet
    assert ran["aliased_chardet"].__name__ in ("chardet", "charset_normalizer")


def test_script_imports_urllib3_submodule_by_the_longer_name(tmp_path):
    ran = run_script(
        tmp_path,
        "import requests.packages.urllib3.poolmanager as aliased\n"
        "from requests.packages.urllib3 import poolmanager as taken\n",
    )
    assert ran["aliased"] is urllib3.poolmanager
    assert ran["taken"] is urllib3.poolmanager
    assert ran["aliased"].__name__ == "urllib3.poolmanager"


def test_script_imports_nested_urllib3_submodule_by_the_longer_name(tmp_path):
    ran = run_script(
        tmp_path,
        "import requests.packages.urllib3.util.retry as aliased\n"
        "from requests.packages.urllib3.util.retry import Retry\n"
        "retry = Retry(total=2, connect=1)\n",
    )
    assert ran["aliased"] is urllib3.util.retry
    assert ran["aliased"].__name__ == "urllib3.util.retry"
    assert isinstance(ran["retry"], urllib3.util.retry.Retry)
    assert (ran["retry"].total, ran["retry"].connect) == (2, 1)
    assert isinstance(urllib3.util.retry.Retry(total=1), ran["Retry"])


def test_script_takes_members_from_aliased_submodules(tmp_path):
    ran = run_script(
        tmp_path,
        "from requests.packages.urllib3.exceptions import InsecureRequestWarning\n"
        "from requests.packages.urllib3.exceptions import LocationParseError\n"
        "from requests.packages.urllib3.poolmanager import PoolManager\n",
    )
    assert issubclass(ran["InsecureRequestWarning"], urllib3.exceptions.HTTPWarning)
    assert ran["InsecureRequestWarning"] == urllib3.exceptions.InsecureRequestWarning
    assert ran["PoolManager"] == urllib3.poolmanager.PoolManager
    with pytest.raises(urllib3.exceptions.LocationParseError) as caught:
        raise ran["LocationParseError"]("bad host")
    assert str(caught.value) == "Failed to parse: bad host"


def test_script_imports_idna_submodule_by_the_longer_name(tmp_path):
    ran = run_script(
        tmp_path,
        "import requests.packages.idna.core as aliased\n"
        "from requests.packages.idna.core import IDNAError\n"
        "from requests.packages.idna import encode\n"
        "encoded = encode('bücher.example')\n",
    )
    assert ran["aliased"] is idna.core
    assert ran["aliased"].__name__ == "idna.core"
    assert ran["encoded"] == b"xn--bcher-kva.example"
    with pytest.raises(ran["IDNAError"]):
        idna.encode("")


def test_script_imports_detection_package_under_its_own_name(tmp_path):
    target = requests.packages.chardet.__name__
    ran = run_script(
        tmp_path,
        f"import requests.packages.{target} as aliased\n"
        "from requests.packages.chardet import detect\n",
    )
    assert ran["aliased"] is requests.packages.chardet
    assert ran["aliased"] is sys.modules[target]
    assert ran["detect"] == requests.packages.chardet.detect


def test_same_script_run_twice_gets_the_same_module_and_table_entry(tmp_path):
    source = "import requests.packages.urllib3.exceptions as aliased\n"
    first = run_script(tmp_path, source)
    registered = sys.modules["requests.packages.urllib3.exceptions"]
    second = run_script(tmp_path, source)
    assert first["aliased"] is second["aliased"]
    assert first["aliased"] is urllib3.exceptions
    assert registered is urllib3.exceptions
    assert sys.modules["requests.packages.urllib3.exceptions"] is registered


def test_script_importing_a_name_that_is_no_dependency_fails(tmp_path):
    with pytest.raises(ImportError):
        run_script(tmp_path, "import requests.packages.simplejson\n")
    assert "requests.packages.simplejson" not in sys.modules


def test_script_importing_a_submodule_urllib3_does_not_have_fails(tmp_path):
    with pytest.raises(ImportError):
        run_script(tmp_path, "import requests.packages.urllib3.no_such_submodule\n")
    assert "requests.packages.urllib3.no_such_submodule" not in sys.modules
    assert "urllib3.no_such_submodule" not in sys.modules
