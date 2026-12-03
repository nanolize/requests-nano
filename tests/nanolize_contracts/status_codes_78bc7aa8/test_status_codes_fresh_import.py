"""What ``requests.codes`` holds when the package is imported anew.

The table of names is filled while ``requests`` is imported.  Each test here
imports the package the way a new interpreter does (with no module of it loaded
yet), reads ``requests.codes`` of that import and puts the modules that were
loaded before back, so that nothing else sees the second copy.
"""

import sys

import pytest


def is_project_module(name):
    return name == "requests" or name.startswith("requests.")


def codes_of_a_new_import():
    loaded = {
        name: module for name, module in sys.modules.items() if is_project_module(name)
    }
    for name in loaded:
        sys.modules.pop(name)
    try:
        import requests

        return requests.codes
    finally:
        for name in [name for name in sys.modules if is_project_module(name)]:
            sys.modules.pop(name)
        sys.modules.update(loaded)


def test_new_import_gives_documented_examples():
    codes = codes_of_a_new_import()
    assert codes["temporary_redirect"] == 307
    assert codes.teapot == 418
    assert codes["\\o/"] == 200
    assert codes.ok == 200
    assert codes.OK == 200
    assert codes.okay == 200
    assert repr(codes) == "<lookup 'status_codes'>"


def test_new_import_gives_one_code_for_each_first_name():
    codes = codes_of_a_new_import()
    expected = {
        "continue": 100,
        "switching_protocols": 101,
        "processing": 102,
        "checkpoint": 103,
        "request_uri_too_long": 122,
        "ok": 200,
        "created": 201,
        "accepted": 202,
        "non_authoritative_info": 203,
        "no_content": 204,
        "reset_content": 205,
        "partial_content": 206,
        "multi_status": 207,
        "already_reported": 208,
        "im_used": 226,
        "multiple_choices": 300,
        "moved_permanently": 301,
        "found": 302,
        "see_other": 303,
        "not_modified": 304,
        "use_proxy": 305,
        "switch_proxy": 306,
        "temporary_redirect": 307,
        "permanent_redirect": 308,
        "bad_request": 400,
        "unauthorized": 401,
        "payment_required": 402,
        "forbidden": 403,
        "not_found": 404,
        "method_not_allowed": 405,
        "not_acceptable": 406,
        "proxy_authentication_required": 407,
        "request_timeout": 408,
        "conflict": 409,
        "gone": 410,
        "length_required": 411,
        "precondition_failed": 412,
        "request_entity_too_large": 413,
        "request_uri_too_large": 414,
        "unsupported_media_type": 415,
        "requested_range_not_satisfiable": 416,
        "expectation_failed": 417,
        "im_a_teapot": 418,
        "misdirected_request": 421,
        "unprocessable_entity": 422,
        "locked": 423,
        "failed_dependency": 424,
        "unordered_collection": 425,
        "upgrade_required": 426,
        "precondition_required": 428,
        "too_many_requests": 429,
        "header_fields_too_large": 431,
        "no_response": 444,
        "retry_with": 449,
        "blocked_by_windows_parental_controls": 450,
        "unavailable_for_legal_reasons": 451,
        "client_closed_request": 499,
        "internal_server_error": 500,
        "not_implemented": 501,
        "bad_gateway": 502,
        "service_unavailable": 503,
        "gateway_timeout": 504,
        "http_version_not_supported": 505,
        "variant_also_negotiates": 506,
        "insufficient_storage": 507,
        "bandwidth_limit_exceeded": 509,
        "not_extended": 510,
        "network_authentication_required": 511,
    }
    assert {name: codes[name] for name in expected} == expected
    assert {name: codes.get(name.upper()) for name in expected} == expected
    assert {name: getattr(codes, name) for name in expected} == expected


def test_new_import_gives_aliases_and_symbols():
    codes = codes_of_a_new_import()
    expected = {
        "early-hints": 102,
        "okay": 200,
        "all_ok": 200,
        "all_okay": 200,
        "all_good": 200,
        "\\o/": 200,
        "\u2713": 200,
        "moved": 301,
        "\\o-": 301,
        "other": 303,
        "temporary": 307,
        "resume": 308,
        "bad": 400,
        "-o-": 404,
        "timeout": 408,
        "teapot": 418,
        "i_am_a_teapot": 418,
        "unordered": 425,
        "too_early": 425,
        "too_many": 429,
        "none": 444,
        "server_error": 500,
        "/o\\": 500,
        "\u2717": 500,
        "unavailable": 503,
        "network_auth": 511,
    }
    assert {name: codes[name] for name in expected} == expected
    # Upper case exists for a name unless it starts with a backslash or a slash.
    assert codes["EARLY-HINTS"] == 102
    assert codes["-O-"] == 404
    assert codes.TEAPOT == 418
    assert codes["\\O/"] is None
    assert codes["\\O-"] is None
    assert codes["/O\\"] is None


def test_new_import_gives_the_higher_code_for_a_name_under_two():
    codes = codes_of_a_new_import()
    assert codes.uri_too_long == 414
    assert codes.URI_TOO_LONG == 414
    assert codes.request_uri_too_long == 122
    assert codes.precondition == 428
    assert codes.PRECONDITION == 428
    assert codes.precondition_failed == 412


def test_new_import_knows_no_other_spelling():
    codes = codes_of_a_new_import()
    for name in ("", "Ok", "Not_Found", "not_a_status", "200"):
        assert codes[name] is None, name
        assert codes.get(name) is None, name
        assert codes.get(name, 599) == 599, name
        with pytest.raises(AttributeError):
            getattr(codes, name)


def test_two_imports_give_equal_tables_and_leave_the_loaded_package_alone():
    import requests

    before = sorted(name for name in sys.modules if is_project_module(name))
    first = codes_of_a_new_import()
    second = codes_of_a_new_import()
    names = ("ok", "OK", "not_found", "too_early", "\\o/", "uri_too_long", "nope")
    assert [first[name] for name in names] == [200, 200, 404, 425, 200, 414, None]
    assert [second[name] for name in names] == [200, 200, 404, 425, 200, 414, None]
    # The package that was loaded before is the one that is loaded afterwards.
    assert sorted(name for name in sys.modules if is_project_module(name)) == before
    assert requests.codes.get("teapot") == 418
