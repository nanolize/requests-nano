"""Lookups in ``requests.codes``: edges of the names and how a miss reads."""

import requests


def scenario_repr_of_codes():
    return repr(requests.codes)


def scenario_item_lookup_of_every_documented_example():
    codes = requests.codes
    return [codes["temporary_redirect"], codes.teapot, codes["\\o/"], codes.OK]


def scenario_attribute_lookup_of_unknown_name():
    codes = requests.codes
    return codes.not_a_status


def scenario_attribute_lookup_of_mixed_case_name():
    codes = requests.codes
    return codes.Not_Found


def scenario_attribute_lookup_of_upper_case_backslash_symbol():
    return getattr(requests.codes, "\\O/")


def scenario_item_lookup_of_empty_name():
    codes = requests.codes
    return codes[""]


def scenario_item_lookup_of_integer_code():
    codes = requests.codes
    return [codes[200], codes.get(200), codes.get(200, -1)]


def scenario_item_lookup_of_name_with_surrounding_space():
    codes = requests.codes
    return [codes[" ok"], codes["ok "], codes["ok"]]


def scenario_get_with_default_for_known_and_unknown_name():
    codes = requests.codes
    return [codes.get("gone", "d"), codes.get("GONE", "d"), codes.get("Gone", "d")]


def scenario_symbol_names_lower_and_upper():
    codes = requests.codes
    names = ["\\o/", "\\O/", "\\o-", "\\O-", "/o\\", "/O\\", "-o-", "-O-"]
    return [[name, codes[name]] for name in names]


def scenario_check_mark_names():
    codes = requests.codes
    return [codes["\u2713"], codes["\u2717"]]


def scenario_hyphenated_name_lower_upper_and_underscored():
    codes = requests.codes
    return [codes["early-hints"], codes["EARLY-HINTS"], codes["early_hints"]]


def scenario_names_listed_under_two_codes():
    codes = requests.codes
    return {
        "uri_too_long": codes["uri_too_long"],
        "URI_TOO_LONG": codes["URI_TOO_LONG"],
        "request_uri_too_long": codes["request_uri_too_long"],
        "request_uri_too_large": codes["request_uri_too_large"],
        "precondition": codes["precondition"],
        "PRECONDITION": codes["PRECONDITION"],
        "precondition_failed": codes["precondition_failed"],
        "precondition_required": codes["precondition_required"],
    }


def scenario_names_that_look_like_other_python_words():
    codes = requests.codes
    return [codes["continue"], codes["none"], codes["NONE"], codes["CONTINUE"]]


def scenario_same_unknown_name_looked_up_three_ways_twice():
    codes = requests.codes
    first = [codes["absent"], codes.get("absent"), hasattr(codes, "absent")]
    second = [codes["absent"], codes.get("absent"), hasattr(codes, "absent")]
    return [first, second]


def scenario_membership_length_and_iteration_of_codes():
    codes = requests.codes
    return ["ok" in codes, len(codes), sorted(codes)]


def scenario_redirect_names():
    codes = requests.codes
    names = [
        "moved",
        "found",
        "other",
        "temporary_redirect",
        "permanent_redirect",
        "see_other",
        "moved_permanently",
        "resume_incomplete",
        "resume",
        "temporary_moved",
    ]
    return [[name, codes[name], codes[name.upper()]] for name in names]
