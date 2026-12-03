"""The lookup of HTTP status codes by their names, through ``requests.codes``."""

import pytest

import requests
from requests.structures import LookupDict

# Every name the table gives a code, by code.  Two names stand under two codes
# ("uri_too_long" under 122 and 414, "precondition" under 412 and 428); they are
# listed under the code a lookup answers with and tested on their own below.
NAMES_BY_CODE = (
    (100, ("continue",)),
    (101, ("switching_protocols",)),
    (102, ("processing", "early-hints")),
    (103, ("checkpoint",)),
    (122, ("request_uri_too_long",)),
    (200, ("ok", "okay", "all_ok", "all_okay", "all_good", "\\o/", "\u2713")),
    (201, ("created",)),
    (202, ("accepted",)),
    (203, ("non_authoritative_info", "non_authoritative_information")),
    (204, ("no_content",)),
    (205, ("reset_content", "reset")),
    (206, ("partial_content", "partial")),
    (207, ("multi_status", "multiple_status", "multi_stati", "multiple_stati")),
    (208, ("already_reported",)),
    (226, ("im_used",)),
    (300, ("multiple_choices",)),
    (301, ("moved_permanently", "moved", "\\o-")),
    (302, ("found",)),
    (303, ("see_other", "other")),
    (304, ("not_modified",)),
    (305, ("use_proxy",)),
    (306, ("switch_proxy",)),
    (307, ("temporary_redirect", "temporary_moved", "temporary")),
    (308, ("permanent_redirect", "resume_incomplete", "resume")),
    (400, ("bad_request", "bad")),
    (401, ("unauthorized",)),
    (402, ("payment_required", "payment")),
    (403, ("forbidden",)),
    (404, ("not_found", "-o-")),
    (405, ("method_not_allowed", "not_allowed")),
    (406, ("not_acceptable",)),
    (407, ("proxy_authentication_required", "proxy_auth", "proxy_authentication")),
    (408, ("request_timeout", "timeout")),
    (409, ("conflict",)),
    (410, ("gone",)),
    (411, ("length_required",)),
    (412, ("precondition_failed",)),
    (413, ("request_entity_too_large", "content_too_large")),
    (414, ("request_uri_too_large", "uri_too_long")),
    (415, ("unsupported_media_type", "unsupported_media", "media_type")),
    (
        416,
        (
            "requested_range_not_satisfiable",
            "requested_range",
            "range_not_satisfiable",
        ),
    ),
    (417, ("expectation_failed",)),
    (418, ("im_a_teapot", "teapot", "i_am_a_teapot")),
    (421, ("misdirected_request",)),
    (422, ("unprocessable_entity", "unprocessable", "unprocessable_content")),
    (423, ("locked",)),
    (424, ("failed_dependency", "dependency")),
    (425, ("unordered_collection", "unordered", "too_early")),
    (426, ("upgrade_required", "upgrade")),
    (428, ("precondition_required", "precondition")),
    (429, ("too_many_requests", "too_many")),
    (431, ("header_fields_too_large", "fields_too_large")),
    (444, ("no_response", "none")),
    (449, ("retry_with", "retry")),
    (450, ("blocked_by_windows_parental_controls", "parental_controls")),
    (451, ("unavailable_for_legal_reasons", "legal_reasons")),
    (499, ("client_closed_request",)),
    (500, ("internal_server_error", "server_error", "/o\\", "\u2717")),
    (501, ("not_implemented",)),
    (502, ("bad_gateway",)),
    (503, ("service_unavailable", "unavailable")),
    (504, ("gateway_timeout",)),
    (505, ("http_version_not_supported", "http_version")),
    (506, ("variant_also_negotiates",)),
    (507, ("insufficient_storage",)),
    (509, ("bandwidth_limit_exceeded", "bandwidth")),
    (510, ("not_extended",)),
    (
        511,
        ("network_authentication_required", "network_auth", "network_authentication"),
    ),
)

# The names that start with a backslash or a slash: they have no upper-case form.
SYMBOLS_WITHOUT_UPPER_CASE = ("\\o/", "\\o-", "/o\\")


def test_documented_examples():
    codes = requests.codes
    assert codes["temporary_redirect"] == 307
    assert codes.teapot == 418
    assert codes["\\o/"] == 200
    assert codes.ok == 200
    assert codes.OK == 200
    assert codes.okay == 200


def test_codes_is_a_lookup_dict_named_status_codes():
    codes = requests.codes
    assert isinstance(codes, LookupDict)
    assert repr(codes) == "<lookup 'status_codes'>"


def test_every_name_gives_its_code_as_item_attribute_and_get():
    codes = requests.codes
    checked = 0
    for code, names in NAMES_BY_CODE:
        for name in names:
            assert codes[name] == code, name
            assert codes.get(name) == code, name
            assert getattr(codes, name) == code, name
            assert isinstance(codes[name], int), name
            checked += 1
    assert checked == 124


def test_every_plain_name_has_an_upper_case_form():
    codes = requests.codes
    checked = 0
    for code, names in NAMES_BY_CODE:
        for name in names:
            if name in SYMBOLS_WITHOUT_UPPER_CASE:
                continue
            assert codes[name.upper()] == code, name
            assert codes.get(name.upper()) == code, name
            assert getattr(codes, name.upper()) == code, name
            checked += 1
    assert checked == 121


def test_upper_case_of_names_with_other_characters():
    codes = requests.codes
    # A hyphen is kept, the letters around it are upper-cased.
    assert codes["early-hints"] == 102
    assert codes["EARLY-HINTS"] == 102
    assert codes["-o-"] == 404
    assert codes["-O-"] == 404
    # The check marks have no case: one name, one code.
    assert codes["\u2713"] == 200
    assert codes["\u2717"] == 500


@pytest.mark.parametrize(
    "name, upper, code",
    [
        ("\\o/", "\\O/", 200),
        ("\\o-", "\\O-", 301),
        ("/o\\", "/O\\", 500),
    ],
)
def test_names_starting_with_slash_or_backslash_have_no_upper_case(name, upper, code):
    codes = requests.codes
    assert codes[name] == code
    assert codes.get(name) == code
    assert getattr(codes, name) == code
    assert codes[upper] is None
    assert codes.get(upper) is None
    assert codes.get(upper, "missing") == "missing"
    assert hasattr(codes, upper) is False


def test_a_name_under_two_codes_gives_the_higher_one():
    codes = requests.codes
    # "uri_too_long" stands under 122 and under 414.
    assert codes.uri_too_long == 414
    assert codes.URI_TOO_LONG == 414
    assert codes["uri_too_long"] == 414
    assert codes.request_uri_too_long == 122
    assert codes.request_uri_too_large == 414
    # "precondition" stands under 412 and under 428.
    assert codes.precondition == 428
    assert codes.PRECONDITION == 428
    assert codes.get("precondition") == 428
    assert codes.precondition_failed == 412
    assert codes.precondition_required == 428


def test_aliases_of_one_code_are_equal():
    codes = requests.codes
    assert codes.ok == codes.okay == codes.all_ok == codes.all_good == 200
    assert codes.moved == codes.moved_permanently == 301
    assert codes.im_a_teapot == codes.teapot == codes.i_am_a_teapot == 418
    assert codes.server_error == codes.internal_server_error == 500


@pytest.mark.parametrize(
    "name",
    ["", "Ok", "Not_Found", "Teapot", "not_a_status", "ok ", " ok", "200", "o/"],
)
def test_unknown_name(name):
    codes = requests.codes
    assert codes[name] is None
    assert codes.get(name) is None
    assert codes.get(name, 599) == 599
    assert hasattr(codes, name) is False
    with pytest.raises(AttributeError):
        getattr(codes, name)


def test_lookup_is_by_name_and_not_by_number():
    codes = requests.codes
    assert codes[200] is None
    assert codes.get(404) is None
    assert codes.get(404, "no such name") == "no such name"


def test_unknown_name_stays_unknown_after_lookups():
    codes = requests.codes
    assert codes["never_a_status"] is None
    assert codes.get("never_a_status", 1) == 1
    # Neither lookup has made the name known.
    assert codes["never_a_status"] is None
    assert codes.get("never_a_status", 2) == 2
    assert hasattr(codes, "never_a_status") is False
    # A known name is answered the same on every lookup.
    assert codes["not_found"] == 404
    assert codes["not_found"] == 404
    assert codes.get("not_found", 2) == 404
