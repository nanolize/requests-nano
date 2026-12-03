"""Inputs to requests.structures.LookupDict whose results are recorded."""

import requests
from requests.structures import LookupDict


def scenario_lookup_repr_of_various_names():
    names = ["test", "", None, 5, "it's", ("a", 1)]
    return [repr(LookupDict(name)) for name in names]


def scenario_lookup_repr_without_name():
    lookup = LookupDict()
    return [repr(lookup), str(lookup), lookup.name]


def scenario_lookup_unknown_attribute():
    return LookupDict("test").not_a_key


def scenario_lookup_unknown_attribute_through_getattr_method():
    return LookupDict("test").__getattr__("Bad Name")


def scenario_lookup_unknown_key_by_item_and_get():
    lookup = LookupDict("test")
    return [lookup["nope"], lookup.get("nope"), lookup.get("nope", 3), len(lookup)]


def scenario_lookup_key_called_name():
    lookup = LookupDict("test")
    return [lookup["name"], lookup.get("name"), lookup.get("name", "other")]


def scenario_lookup_item_stored_by_subscript():
    lookup = LookupDict("test")
    lookup["stored"] = 1
    return [
        lookup["stored"],
        lookup.get("stored"),
        lookup.get("stored", 2),
        len(lookup),
        list(lookup),
        "stored" in lookup,
        hasattr(lookup, "stored"),
    ]


def scenario_lookup_two_positional_arguments():
    return repr(LookupDict("a", "b"))


def scenario_lookup_get_without_key():
    return LookupDict("test").get()


def scenario_lookup_status_codes_known_and_unknown_names():
    codes = requests.codes
    return [
        repr(codes),
        codes["ok"],
        codes["OK"],
        codes.get("not_found"),
        codes["nope"],
        codes.get("nope", -1),
        codes.__getattr__("teapot"),
        hasattr(codes, "nope"),
    ]


def scenario_lookup_status_codes_unknown_attribute():
    return requests.codes.no_such_status
