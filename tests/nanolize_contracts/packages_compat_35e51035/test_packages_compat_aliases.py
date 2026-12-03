"""The legacy aliases below requests.packages, as attributes and in sys.modules."""

import sys
import types

import idna
import pytest
import urllib3

import requests

# Submodules that a bare import of the dependency itself loads, so they are
# loaded whenever the packages module is.
URLLIB3_LOADED = (
    "connectionpool",
    "exceptions",
    "fields",
    "filepost",
    "poolmanager",
    "response",
    "util",
    "util.retry",
    "util.timeout",
    "util.url",
)
IDNA_LOADED = ("core", "idnadata", "intranges", "package_data")


def chosen_detector_name():
    return requests.packages.chardet.__name__


def test_urllib3_attribute_is_the_installed_urllib3():
    assert isinstance(requests.packages.urllib3, types.ModuleType)
    assert requests.packages.urllib3 is urllib3
    assert requests.packages.urllib3.__name__ == "urllib3"
    assert requests.packages.urllib3.__version__ == urllib3.__version__


def test_idna_attribute_is_the_installed_idna():
    assert isinstance(requests.packages.idna, types.ModuleType)
    assert requests.packages.idna is idna
    assert requests.packages.idna.__name__ == "idna"
    assert requests.packages.idna.encode("bücher.example") == b"xn--bcher-kva.example"


def test_chardet_attribute_is_the_chosen_detection_package():
    detector = requests.packages.chardet
    assert isinstance(detector, types.ModuleType)
    assert detector.__name__ in ("chardet", "charset_normalizer")
    assert sys.modules[detector.__name__] is detector
    assert callable(detector.detect)
    result = detector.detect(b"plain ascii text")
    assert result["encoding"].lower() in ("ascii", "utf-8", "utf_8")


def test_packages_module_is_registered_as_requests_packages():
    assert sys.modules["requests.packages"] is requests.packages
    assert requests.packages.__name__ == "requests.packages"


@pytest.mark.parametrize("name", ["urllib3", "idna"])
def test_top_level_package_is_registered_below_packages(name):
    aliased = sys.modules["requests.packages." + name]
    assert aliased is sys.modules[name]
    assert aliased is getattr(requests.packages, name)
    assert aliased.__name__ == name


@pytest.mark.parametrize("sub", URLLIB3_LOADED)
def test_loaded_urllib3_submodule_is_registered_as_same_module(sub):
    plain = "urllib3." + sub
    assert plain in sys.modules
    aliased = sys.modules["requests.packages." + plain]
    assert aliased is sys.modules[plain]
    # The alias is the module itself, so it keeps its own dotted name.
    assert aliased.__name__ == plain


@pytest.mark.parametrize("sub", IDNA_LOADED)
def test_loaded_idna_submodule_is_registered_as_same_module(sub):
    plain = "idna." + sub
    assert plain in sys.modules
    aliased = sys.modules["requests.packages." + plain]
    assert aliased is sys.modules[plain]
    assert aliased.__name__ == plain


def test_detection_package_is_registered_under_its_own_name_and_as_chardet():
    target = chosen_detector_name()
    detector = sys.modules[target]
    assert sys.modules["requests.packages." + target] is detector
    assert sys.modules["requests.packages.chardet"] is detector
    assert requests.packages.chardet is detector


def test_detection_submodules_are_registered_under_both_prefixes():
    target = chosen_detector_name()
    prefix = "requests.packages." + target + "."
    own_names = sorted(name for name in sys.modules if name.startswith(prefix))
    # Both known detection packages load submodules of their own on import.
    assert own_names
    for own_name in own_names:
        rest = own_name[len(prefix) :]
        module = sys.modules[own_name]
        assert module is sys.modules[target + "." + rest]
        assert sys.modules["requests.packages.chardet." + rest] is module
        assert module.__name__ == target + "." + rest


def test_every_alias_of_a_dependency_points_at_the_module_of_the_plain_name():
    prefix = "requests.packages."
    checked = []
    for name in sorted(sys.modules):
        if not name.startswith((prefix + "urllib3.", prefix + "idna.")):
            continue
        plain = name[len(prefix) :]
        if plain not in sys.modules:
            continue
        assert sys.modules[name] is sys.modules[plain], name
        checked.append(plain)
    assert "urllib3.poolmanager" in checked
    assert "idna.core" in checked
    assert len(checked) >= len(URLLIB3_LOADED) + len(IDNA_LOADED)


def test_aliased_exceptions_are_caught_by_the_plain_names_and_back():
    aliased = sys.modules["requests.packages.urllib3.exceptions"]
    with pytest.raises(urllib3.exceptions.LocationParseError) as caught:
        raise aliased.LocationParseError("bad host")
    assert str(caught.value) == "Failed to parse: bad host"
    with pytest.raises(aliased.HTTPError):
        raise urllib3.exceptions.MaxRetryError(None, "/path")
    aliased_idna = sys.modules["requests.packages.idna.core"]
    with pytest.raises(aliased_idna.IDNAError):
        idna.encode("")


def test_attribute_chain_of_older_callers_reaches_urllib3_members():
    assert requests.packages.urllib3.exceptions is urllib3.exceptions
    assert requests.packages.urllib3.util.retry is urllib3.util.retry
    assert requests.packages.urllib3.poolmanager is urllib3.poolmanager
    assert requests.packages.idna.core is idna.core
    retry = requests.packages.urllib3.util.retry.Retry(total=3, connect=1)
    assert isinstance(retry, urllib3.util.retry.Retry)
    assert (retry.total, retry.connect) == (3, 1)


def test_aliases_are_stable_across_repeated_lookups_and_reimport():
    first = sys.modules["requests.packages.urllib3.poolmanager"]
    import requests.packages as again

    assert again is requests.packages
    assert again.urllib3 is urllib3
    assert sys.modules["requests.packages.urllib3.poolmanager"] is first
    assert first is urllib3.poolmanager


def test_from_packages_import_gives_the_three_packages():
    from requests.packages import chardet as aliased_chardet
    from requests.packages import idna as aliased_idna
    from requests.packages import urllib3 as aliased_urllib3

    assert aliased_urllib3 is urllib3
    assert aliased_idna is idna
    assert aliased_chardet is requests.packages.chardet
    assert aliased_chardet is sys.modules[aliased_chardet.__name__]


def test_unknown_name_is_no_attribute_and_not_registered():
    assert not hasattr(requests.packages, "simplejson")
    assert "requests.packages.simplejson" not in sys.modules
    with pytest.raises(AttributeError):
        requests.packages.simplejson
