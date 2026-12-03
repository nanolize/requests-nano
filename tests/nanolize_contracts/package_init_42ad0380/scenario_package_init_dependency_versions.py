"""What the entry of requests shows for versions of its dependencies."""

import logging
import sys
import types
import warnings

import urllib3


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


def import_shows(urllib3_version, chardet_version, charset_normalizer_version):
    """What the entry of the package shows where the three dependencies report these
    versions: how many names its __all__ holds, and its warnings, each as
    [name of its category, message]."""
    package, shown = run_entry(
        urllib3_version, chardet_version, charset_normalizer_version
    )
    return {
        "public_names": len(list(package.__all__)),
        "warnings": [list(item) for item in shown],
    }


def scenario_urllib3_1_21_1_dev0():
    return import_shows("1.21.1.dev0", None, "3.4.0")


def scenario_urllib3_four_components():
    return import_shows("2.0.0.0", None, "3.4.0")


def scenario_urllib3_1_21_with_letters_in_patch():
    return import_shows("1.21.x", None, "3.4.0")


def scenario_urllib3_2_with_letters_in_minor():
    return import_shows("2.x.0", None, "3.4.0")


def scenario_urllib3_leading_zeros():
    return import_shows("01.021.01", None, "3.4.0")


def scenario_urllib3_1_021():
    return import_shows("1.021", None, "3.4.0")


def scenario_urllib3_1_20_99():
    return import_shows("1.20.99", None, "3.4.0")


def scenario_urllib3_1_22_0():
    return import_shows("1.22.0", None, "3.4.0")


def scenario_urllib3_0_0_0():
    return import_shows("0.0.0", None, "3.4.0")


def scenario_urllib3_surrounding_spaces():
    return import_shows(" 2.0.0 ", None, "3.4.0")


def scenario_urllib3_trailing_dot():
    return import_shows("2.0.", None, "3.4.0")


def scenario_urllib3_1_20_and_chardet_8():
    return import_shows("1.20.0", "8.0.0", "4.0.0")


def scenario_chardet_3_0_2_rc1():
    return import_shows("2.2.0", "3.0.2rc1", None)


def scenario_chardet_3_0_3():
    return import_shows("2.2.0", "3.0.3", None)


def scenario_chardet_2_99_99():
    return import_shows("2.2.0", "2.99.99", None)


def scenario_chardet_7_0_0():
    return import_shows("2.2.0", "7.0.0", None)


def scenario_chardet_four_components():
    return import_shows("2.2.0", "5.2.0.1", None)


def scenario_chardet_one_component():
    return import_shows("2.2.0", "5", None)


def scenario_chardet_empty_version_with_charset_normalizer():
    return import_shows("2.2.0", "", "3.4.0")


def scenario_chardet_empty_version_with_old_charset_normalizer():
    return import_shows("2.2.0", "", "1.0.0")


def scenario_chardet_empty_version_alone():
    return import_shows("2.2.0", "", None)


def scenario_chardet_3_0_1_with_charset_normalizer_3():
    return import_shows("2.2.0", "3.0.1", "3.4.0")


def scenario_charset_normalizer_2_0_0_b1():
    return import_shows("2.2.0", None, "2.0.0b1")


def scenario_charset_normalizer_1_99_99():
    return import_shows("2.2.0", None, "1.99.99")


def scenario_charset_normalizer_3_0_0():
    return import_shows("2.2.0", None, "3.0.0")


def scenario_charset_normalizer_four_components():
    return import_shows("2.2.0", None, "3.4.0.1")


def scenario_charset_normalizer_one_component():
    return import_shows("2.2.0", None, "3")


def scenario_charset_normalizer_empty_version():
    return import_shows("2.2.0", None, "")


def scenario_charset_normalizer_negative_major():
    return import_shows("2.2.0", None, "-1.0.0")


def scenario_old_urllib3_then_supported_then_old_again():
    return [
        import_shows("1.20.0", None, "3.4.0"),
        import_shows("2.2.0", None, "3.4.0"),
        import_shows("1.20.0", None, "3.4.0"),
    ]


def scenario_no_detection_dependency_twice():
    return [import_shows("2.2.0", None, None), import_shows("2.2.0", None, None)]


def scenario_names_of_all_of_a_new_import_in_their_order():
    package, added = import_anew()
    return list(package.__all__)


def scenario_handlers_a_new_import_gives_the_package_logger():
    package, added = import_anew()
    return [handler.__class__.__name__ for handler in added]


def scenario_filters_a_new_import_sets_around_an_error_filter():
    with warnings.catch_warnings():
        warnings.resetwarnings()
        warnings.simplefilter("error", UserWarning)
        import_anew()
        filters = [[item[0], item[2].__name__] for item in warnings.filters]
    return [filters[0], filters[-1], ["error", "UserWarning"] in filters]
