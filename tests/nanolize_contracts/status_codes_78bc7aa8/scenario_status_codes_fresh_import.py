"""``requests.codes`` of a new import of the package.

Each case imports ``requests`` with none of its modules loaded, the way a new
interpreter does, reads ``requests.codes`` of that import and puts the modules
that were loaded before back.
"""

import sys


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


def scenario_new_import_repr_and_documented_examples():
    codes = codes_of_a_new_import()
    return [repr(codes), codes["temporary_redirect"], codes.teapot, codes["\\o/"]]


def scenario_new_import_informational_and_success_names():
    codes = codes_of_a_new_import()
    names = [
        "continue",
        "switching_protocols",
        "processing",
        "early-hints",
        "checkpoint",
        "uri_too_long",
        "request_uri_too_long",
        "ok",
        "okay",
        "all_ok",
        "all_okay",
        "all_good",
        "created",
        "accepted",
        "non_authoritative_info",
        "non_authoritative_information",
        "no_content",
        "reset_content",
        "reset",
        "partial_content",
        "partial",
        "multi_status",
        "multiple_status",
        "multi_stati",
        "multiple_stati",
        "already_reported",
        "im_used",
    ]
    return [[name, codes[name], codes[name.upper()]] for name in names]


def scenario_new_import_client_error_names():
    codes = codes_of_a_new_import()
    names = [
        "bad_request",
        "bad",
        "unauthorized",
        "payment_required",
        "payment",
        "forbidden",
        "not_found",
        "method_not_allowed",
        "not_allowed",
        "not_acceptable",
        "proxy_authentication_required",
        "proxy_auth",
        "proxy_authentication",
        "request_timeout",
        "timeout",
        "conflict",
        "gone",
        "length_required",
        "precondition_failed",
        "precondition",
        "request_entity_too_large",
        "content_too_large",
        "request_uri_too_large",
        "unsupported_media_type",
        "unsupported_media",
        "media_type",
        "requested_range_not_satisfiable",
        "requested_range",
        "range_not_satisfiable",
        "expectation_failed",
        "im_a_teapot",
        "teapot",
        "i_am_a_teapot",
        "misdirected_request",
        "unprocessable_entity",
        "unprocessable",
        "unprocessable_content",
        "locked",
        "failed_dependency",
        "dependency",
        "unordered_collection",
        "unordered",
        "too_early",
        "upgrade_required",
        "upgrade",
        "precondition_required",
        "too_many_requests",
        "too_many",
        "header_fields_too_large",
        "fields_too_large",
        "no_response",
        "none",
        "retry_with",
        "retry",
        "blocked_by_windows_parental_controls",
        "parental_controls",
        "unavailable_for_legal_reasons",
        "legal_reasons",
        "client_closed_request",
    ]
    return [[name, codes[name], codes[name.upper()]] for name in names]


def scenario_new_import_server_error_names():
    codes = codes_of_a_new_import()
    names = [
        "internal_server_error",
        "server_error",
        "not_implemented",
        "bad_gateway",
        "service_unavailable",
        "unavailable",
        "gateway_timeout",
        "http_version_not_supported",
        "http_version",
        "variant_also_negotiates",
        "insufficient_storage",
        "bandwidth_limit_exceeded",
        "bandwidth",
        "not_extended",
        "network_authentication_required",
        "network_auth",
        "network_authentication",
    ]
    return [[name, codes[name], codes[name.upper()]] for name in names]


def scenario_new_import_symbol_names_lower_and_upper():
    codes = codes_of_a_new_import()
    names = ["\\o/", "\\O/", "\\o-", "\\O-", "/o\\", "/O\\", "-o-", "-O-"]
    return [[name, codes[name]] for name in names]


def scenario_new_import_unknown_attribute():
    return codes_of_a_new_import().not_a_status


def scenario_new_import_twice_same_names():
    first = codes_of_a_new_import()
    second = codes_of_a_new_import()
    names = ["ok", "OK", "Ok", "not_found", "too_early", "nope"]
    return [[first[name] for name in names], [second[name] for name in names]]
