"""What the legacy aliases below requests.packages show for single lookups."""

import sys

import idna
import urllib3

import requests


def scenario_urllib3_attribute_name_and_identity():
    module = requests.packages.urllib3
    return [module.__name__, module is urllib3]


def scenario_idna_attribute_name_and_identity():
    module = requests.packages.idna
    return [module.__name__, module is idna]


def scenario_chardet_attribute_is_registered_under_own_name():
    module = requests.packages.chardet
    return [
        module.__name__ in ("chardet", "charset_normalizer"),
        sys.modules[module.__name__] is module,
        sys.modules["requests.packages." + module.__name__] is module,
        sys.modules["requests.packages.chardet"] is module,
    ]


def scenario_module_table_entry_for_urllib3():
    module = sys.modules["requests.packages.urllib3"]
    return [module.__name__, module is urllib3]


def scenario_module_table_entry_for_idna():
    module = sys.modules["requests.packages.idna"]
    return [module.__name__, module is idna]


def scenario_module_table_entry_for_urllib3_poolmanager():
    module = sys.modules["requests.packages.urllib3.poolmanager"]
    return [module.__name__, module is sys.modules["urllib3.poolmanager"]]


def scenario_module_table_entry_for_urllib3_exceptions():
    module = sys.modules["requests.packages.urllib3.exceptions"]
    return [module.__name__, module is sys.modules["urllib3.exceptions"]]


def scenario_module_table_entry_for_urllib3_util_retry():
    module = sys.modules["requests.packages.urllib3.util.retry"]
    return [module.__name__, module is sys.modules["urllib3.util.retry"]]


def scenario_module_table_entry_for_urllib3_connectionpool():
    module = sys.modules["requests.packages.urllib3.connectionpool"]
    return [module.__name__, module is sys.modules["urllib3.connectionpool"]]


def scenario_module_table_entry_for_idna_core():
    module = sys.modules["requests.packages.idna.core"]
    return [module.__name__, module is sys.modules["idna.core"]]


def scenario_module_table_entry_for_idna_idnadata():
    module = sys.modules["requests.packages.idna.idnadata"]
    return [module.__name__, module is sys.modules["idna.idnadata"]]


def scenario_detection_submodules_mirrored_under_chardet_prefix():
    target = requests.packages.chardet.__name__
    prefix = "requests.packages." + target + "."
    own_names = sorted(name for name in sys.modules if name.startswith(prefix))
    same_under_own_name = []
    same_under_chardet = []
    for own_name in own_names:
        rest = own_name[len(prefix) :]
        module = sys.modules[target + "." + rest]
        same_under_own_name.append(sys.modules[own_name] is module)
        same_under_chardet.append(
            sys.modules["requests.packages.chardet." + rest] is module
        )
    return [len(own_names) > 0, all(same_under_own_name), all(same_under_chardet)]


def scenario_from_packages_import_urllib3_idna_chardet():
    from requests.packages import chardet as aliased_chardet
    from requests.packages import idna as aliased_idna
    from requests.packages import urllib3 as aliased_urllib3

    return [
        aliased_urllib3.__name__,
        aliased_idna.__name__,
        aliased_urllib3 is urllib3,
        aliased_idna is idna,
        aliased_chardet is requests.packages.chardet,
    ]


def scenario_retry_class_reached_through_aliased_module():
    module = sys.modules["requests.packages.urllib3.util.retry"]
    retry = module.Retry(total=2, connect=1)
    return [
        module.Retry.__module__,
        module.Retry.__qualname__,
        isinstance(retry, sys.modules["urllib3.util.retry"].Retry),
        retry.total,
        retry.connect,
    ]


def scenario_aliased_idna_encodes_unicode_label():
    return requests.packages.idna.encode("bücher.example")


def scenario_aliased_urllib3_parse_url_host_and_port():
    url = requests.packages.urllib3.util.parse_url("http://example.com:8080/a?b=1")
    return [url.scheme, url.host, url.port, url.path, url.query]


def scenario_unknown_attribute_simplejson_is_absent():
    return [
        hasattr(requests.packages, "simplejson"),
        "requests.packages.simplejson" in sys.modules,
    ]


def scenario_aliases_after_importing_packages_again():
    before = sys.modules["requests.packages.urllib3.poolmanager"]
    import requests.packages as again

    after = sys.modules["requests.packages.urllib3.poolmanager"]
    return [again is requests.packages, before is after, again.urllib3 is urllib3]
