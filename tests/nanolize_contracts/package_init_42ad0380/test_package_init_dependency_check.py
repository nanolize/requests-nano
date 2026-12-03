"""The check of the dependency versions that the entry of requests runs."""

import logging
import sys
import types
import warnings

import urllib3

import pytest

import requests

MISMATCH = (
    "urllib3 ({}) or chardet ({})/charset_normalizer ({}) "
    "doesn't match a supported version!"
)
NO_DETECTION = (
    "Unable to find acceptable character detection dependency "
    "(chardet or charset_normalizer)."
)
NOISE = (DeprecationWarning, PendingDeprecationWarning, ImportWarning, ResourceWarning)


def of_the_package(name):
    return name == "requests" or name.startswith("requests.")


def stand_in(name, version):
    """What ``import name`` finds: a module that reports ``version``, or None, with
    which the import fails as it does for a distribution that is not installed."""
    if version is None:
        return None
    module = types.ModuleType(name)
    if name == "urllib3":
        vars(module).update(vars(urllib3))
    vars(module).update({"__version__": version})
    return module


def import_anew(versions=None):
    """Import the package as a process imports it for the first time: no module of
    the package is loaded when ``import requests`` runs. ``versions`` gives what
    urllib3, chardet and charset_normalizer report as their version (None: the
    dependency is not installed); without it the installed ones are used. Gives the
    package this import made and the handlers it gave the logger named "requests".
    Afterwards the modules that were loaded before are back and the handlers are
    taken off again."""
    stand_ins = {}
    if versions is not None:
        names = ("urllib3", "chardet", "charset_normalizer")
        stand_ins = {name: stand_in(name, version) for name, version in zip(names, versions)}
    logger = logging.getLogger("requests")
    handlers = list(logger.handlers)
    loaded = {name: module for name, module in sys.modules.items() if of_the_package(name)}
    replaced = {name: sys.modules[name] for name in stand_ins if name in sys.modules}
    for name in loaded:
        sys.modules.pop(name)
    sys.modules.update(stand_ins)
    added = []
    try:
        import requests as package

        return package, added
    finally:
        for name in [name for name in sys.modules if of_the_package(name)]:
            sys.modules.pop(name)
        sys.modules.update(loaded)
        for name in stand_ins:
            sys.modules.pop(name, None)
        sys.modules.update(replaced)
        for handler in list(logger.handlers):
            if handler not in handlers:
                added.append(handler)
                logger.removeHandler(handler)


def run_entry(urllib3_version, chardet_version, charset_normalizer_version):
    """Import the package anew where the three dependencies report these versions.
    Gives the package and the warnings its import shows, each as (name of its
    category, message)."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        package, added = import_anew(
            (urllib3_version, chardet_version, charset_normalizer_version)
        )
    shown = [
        (warning.category.__name__, str(warning.message))
        for warning in caught
        if not issubclass(warning.category, NOISE)
    ]
    return package, shown


def import_warnings(urllib3_version, chardet_version, charset_normalizer_version):
    """The warnings the entry of the package shows where the three dependencies
    report these versions, each as (name of its category, message)."""
    package, shown = run_entry(
        urllib3_version, chardet_version, charset_normalizer_version
    )
    assert package.__title__ == "requests"
    return shown


@pytest.mark.parametrize(
    "version",
    ["1.21.0", "1.21.1", "1.21", "1.26.18", "2.0.0", "2.0", "2.8.0", "10.0.0"],
)
def test_supported_urllib3_warns_nothing(version):
    assert import_warnings(version, None, "3.4.0") == []


@pytest.mark.parametrize(
    "version",
    ["1.20.9", "1.20", "1.0.0", "0.99.0", "0.9", "2", "2.0.0rc1"],
)
def test_unsupported_urllib3_warns(version):
    assert import_warnings(version, None, "3.4.0") == [
        ("RequestsDependencyWarning", MISMATCH.format(version, None, "3.4.0"))
    ]


@pytest.mark.parametrize(
    "version",
    ["3.0.2", "3.0.4", "5.2.0", "7.99.99", "5.2.0.post1"],
)
def test_supported_chardet_warns_nothing(version):
    assert import_warnings("2.2.0", version, None) == []


@pytest.mark.parametrize(
    "version",
    ["3.0.1", "2.3.0", "8.0.0", "8.0.1", "5.2", "5.2.x"],
)
def test_unsupported_chardet_warns(version):
    assert import_warnings("2.2.0", version, None) == [
        ("RequestsDependencyWarning", MISMATCH.format("2.2.0", version, None))
    ]


@pytest.mark.parametrize(
    "version",
    ["2.0.0", "2.0.12", "3.4.0", "3.99.99"],
)
def test_supported_charset_normalizer_warns_nothing(version):
    assert import_warnings("2.2.0", None, version) == []


@pytest.mark.parametrize(
    "version",
    ["1.9.9", "1.4.1", "4.0.0", "4.1.0", "3.4", "3.x.0"],
)
def test_unsupported_charset_normalizer_warns(version):
    assert import_warnings("2.2.0", None, version) == [
        ("RequestsDependencyWarning", MISMATCH.format("2.2.0", None, version))
    ]


def test_chardet_is_checked_before_charset_normalizer():
    # a supported chardet: the version of charset_normalizer is not looked at
    assert import_warnings("2.2.0", "5.2.0", "1.0.0") == []
    assert import_warnings("2.2.0", "5.2.0", "4.0.0") == []
    # an unsupported chardet: a supported charset_normalizer does not make up for it
    assert import_warnings("2.2.0", "8.0.0", "3.4.0") == [
        ("RequestsDependencyWarning", MISMATCH.format("2.2.0", "8.0.0", "3.4.0"))
    ]


def test_no_character_detection_dependency_warns():
    assert import_warnings("2.2.0", None, None) == [
        ("RequestsDependencyWarning", NO_DETECTION)
    ]


def test_unsupported_urllib3_without_character_detection_warns_of_the_version():
    assert import_warnings("1.20.0", None, None) == [
        ("RequestsDependencyWarning", MISMATCH.format("1.20.0", None, None))
    ]


def test_every_new_import_checks_again():
    assert import_warnings("1.20.0", None, "3.4.0") == [
        ("RequestsDependencyWarning", MISMATCH.format("1.20.0", None, "3.4.0"))
    ]
    assert import_warnings("2.2.0", None, "3.4.0") == []
    assert import_warnings("1.20.0", None, "3.4.0") == [
        ("RequestsDependencyWarning", MISMATCH.format("1.20.0", None, "3.4.0"))
    ]
