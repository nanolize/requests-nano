"""The package entry of requests: its public names and what running it sets up."""

import logging
import runpy
import sys
import types
import warnings

import urllib3

from urllib3.exceptions import DependencyWarning

import requests
import requests.exceptions
import requests.models
import requests.utils

PUBLIC_NAMES = [
    "ConnectTimeout",
    "ConnectionError",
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
]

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


def test_all_holds_the_public_names():
    names = list(requests.__all__)
    assert sorted(names) == sorted(PUBLIC_NAMES)
    assert len(names) == 25
    assert all(isinstance(name, str) for name in names)


def test_all_of_a_first_import_holds_the_public_names():
    fresh, added = import_anew()
    assert sorted(fresh.__all__) == sorted(PUBLIC_NAMES)
    assert len(list(fresh.__all__)) == 25
    for name in PUBLIC_NAMES:
        assert hasattr(fresh, name)


def test_star_import_binds_exactly_the_names_of_all(tmp_path):
    script = tmp_path / "star.py"
    script.write_text("from requests import *\n", encoding="utf-8")
    namespace = runpy.run_path(str(script))
    bound = sorted(name for name in namespace if not name.startswith("__"))
    assert bound == sorted(requests.__all__)
    assert bound == sorted(PUBLIC_NAMES)
    assert namespace["get"] == requests.get
    assert namespace["Session"] == requests.Session
    assert namespace["codes"] == requests.codes
    assert namespace["utils"] == requests.utils
    assert namespace["packages"] == requests.packages


def test_names_of_all_are_the_objects_of_their_modules():
    assert requests.ConnectionError == requests.exceptions.ConnectionError
    assert requests.ConnectTimeout == requests.exceptions.ConnectTimeout
    assert requests.HTTPError == requests.exceptions.HTTPError
    assert requests.JSONDecodeError == requests.exceptions.JSONDecodeError
    assert requests.ReadTimeout == requests.exceptions.ReadTimeout
    assert requests.RequestException == requests.exceptions.RequestException
    assert requests.Timeout == requests.exceptions.Timeout
    assert requests.TooManyRedirects == requests.exceptions.TooManyRedirects
    assert requests.PreparedRequest == requests.models.PreparedRequest
    assert requests.utils.__name__ == "requests.utils"
    assert requests.packages.__name__ == "requests.packages"
    for function in (
        requests.delete,
        requests.get,
        requests.head,
        requests.options,
        requests.patch,
        requests.post,
        requests.put,
        requests.request,
        requests.session,
    ):
        assert callable(function)


def test_first_import_with_the_installed_dependencies_warns_nothing():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        fresh, added = import_anew()
    shown = [
        (warning.category.__name__, str(warning.message))
        for warning in caught
        if not issubclass(warning.category, NOISE)
    ]
    assert shown == []
    assert fresh.__title__ == "requests"


def test_first_import_gives_the_package_logger_one_null_handler():
    logger = logging.getLogger("requests")
    before = list(logger.handlers)
    fresh, added = import_anew()
    assert len(added) == 1
    assert isinstance(added[0], logging.NullHandler)
    # the helper took the new handler off again: the logger is as it was
    assert list(logger.handlers) == before


def test_imported_package_logger_has_a_null_handler_and_no_level():
    logger = logging.getLogger("requests")
    assert any(isinstance(h, logging.NullHandler) for h in logger.handlers)
    assert logger.level == logging.NOTSET
    assert logger.propagate is True


def test_first_import_silences_the_dependency_warnings_of_urllib3():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        warnings.warn("before the import", DependencyWarning)
        import_anew()
        warnings.warn("after the import", DependencyWarning)
        warnings.warn("another warning after the import", UserWarning)
    shown = [
        (warning.category.__name__, str(warning.message))
        for warning in caught
        if not issubclass(warning.category, NOISE)
    ]
    assert shown == [
        ("DependencyWarning", "before the import"),
        ("UserWarning", "another warning after the import"),
    ]


def test_first_import_puts_its_filters_around_the_ones_set_before():
    with warnings.catch_warnings():
        warnings.resetwarnings()
        warnings.simplefilter("error", UserWarning)
        import_anew()
        filters = list(warnings.filters)
    assert len(filters) >= 3
    # in front: urllib3's DependencyWarning is ignored
    assert filters[0][0] == "ignore"
    assert filters[0][2] == DependencyWarning
    # kept: the filter that was set before the import
    kept = [item for item in filters if item[0] == "error"]
    assert len(kept) == 1
    assert kept[0][2] == UserWarning
    # at the end, behind every other filter: FileModeWarning goes off per the default
    assert filters[-1][0] == "default"
    assert filters[-1][2].__name__ == "FileModeWarning"
    assert issubclass(filters[-1][2], Warning)


def test_file_mode_warning_goes_off_once_behind_an_ignore_added_later(tmp_path):
    path = tmp_path / "body.txt"
    path.write_text("abc", encoding="utf-8")
    with warnings.catch_warnings(record=True) as caught:
        warnings.resetwarnings()
        fresh, added = import_anew()
        # a filter appended after the import stands behind the one of the package
        warnings.simplefilter("ignore", append=True)
        with open(path, encoding="utf-8") as stream:
            lengths = [fresh.utils.super_len(stream) for attempt in range(2)]
        warnings.warn("ignored by the appended filter", UserWarning)
    assert lengths == [3, 3]
    # per the default: once for the place that warns, not at every call
    assert [warning.category.__name__ for warning in caught] == ["FileModeWarning"]


def test_ignore_set_before_the_import_also_silences_the_file_mode_warning(tmp_path):
    path = tmp_path / "body.txt"
    path.write_text("abc", encoding="utf-8")
    with warnings.catch_warnings(record=True) as caught:
        warnings.resetwarnings()
        warnings.simplefilter("ignore")
        fresh, added = import_anew()
        with open(path, encoding="utf-8") as stream:
            assert fresh.utils.super_len(stream) == 3
    assert [warning.category.__name__ for warning in caught] == []


def test_second_first_import_repeats_the_setup():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        first, first_added = import_anew()
        second, second_added = import_anew()
        warnings.warn("after both imports", DependencyWarning)
    assert sorted(first.__all__) == sorted(PUBLIC_NAMES)
    assert sorted(second.__all__) == sorted(PUBLIC_NAMES)
    assert len(first_added) == 1
    assert isinstance(first_added[0], logging.NullHandler)
    assert len(second_added) == 1
    assert isinstance(second_added[0], logging.NullHandler)
    assert [w for w in caught if not issubclass(w.category, NOISE)] == []
