"""Inputs to requests.structures.CaseInsensitiveDict whose results are recorded."""

from requests.structures import CaseInsensitiveDict


def scenario_cid_missing_key_lookup_mixed_case():
    cid = CaseInsensitiveDict({"Accept": "a"})
    return cid["Missing-Key"]


def scenario_cid_missing_key_lookup_on_empty_dict():
    return CaseInsensitiveDict()["Accept"]


def scenario_cid_missing_key_delete_mixed_case():
    cid = CaseInsensitiveDict({"Accept": "a"})
    del cid["Missing-Key"]


def scenario_cid_delete_same_key_twice():
    cid = CaseInsensitiveDict({"Accept": "a", "Host": "h"})
    del cid["ACCEPT"]
    del cid["accept"]


def scenario_cid_pop_missing_key_without_default():
    cid = CaseInsensitiveDict({"Accept": "a"})
    return cid.pop("Host")


def scenario_cid_popitem_on_empty_dict():
    return CaseInsensitiveDict().popitem()


def scenario_cid_constructor_given_two_positional_arguments():
    return repr(CaseInsensitiveDict({"a": 1}, {"b": 2}))


def scenario_cid_repr_empty():
    return repr(CaseInsensitiveDict())


def scenario_cid_repr_mixed_values_and_nested_dict():
    cid = CaseInsensitiveDict(
        [("Accept", "a"), ("Count", 3), ("Raw", b"x"), ("None", None)]
    )
    cid["Nested"] = CaseInsensitiveDict({"Inner": 1.5})
    return [repr(cid), str(cid)]


def scenario_cid_repr_after_case_changes_and_delete():
    cid = CaseInsensitiveDict([("one", 1), ("two", 2), ("three", 3)])
    cid["TWO"] = 22
    del cid["One"]
    cid["one"] = 11
    return [repr(cid), list(cid), list(cid.lower_items()), len(cid)]


def scenario_cid_sharp_s_and_double_s_keys():
    cid = CaseInsensitiveDict({"Straße": 1})
    return ["STRASSE" in cid, "straße" in cid, "STRAßE" in cid, len(cid)]


def scenario_cid_dotted_capital_i_key():
    cid = CaseInsensitiveDict({"İD": 1})
    cid["id"] = 2
    return [len(cid), [key.encode("unicode_escape") for key, value in cid.items()]]


def scenario_cid_keys_with_surrounding_spaces():
    cid = CaseInsensitiveDict({" Accept": 1, "Accept ": 2, "accept": 3})
    return [len(cid), "ACCEPT" in cid, " ACCEPT" in cid, repr(cid)]


def scenario_cid_equality_with_non_mappings():
    cid = CaseInsensitiveDict({"Accept": "a"})
    others = [None, 0, "Accept", [("Accept", "a")], ("Accept",)]
    return [[cid == other, cid != other, repr(cid.__eq__(other))] for other in others]


def scenario_cid_equality_with_mappings_of_other_case():
    cid = CaseInsensitiveDict({"Accept": "a", "HOST": "h"})
    others = [
        {"accept": "a", "host": "h"},
        {"ACCEPT": "A", "host": "h"},
        {"accept": "a"},
        {},
        CaseInsensitiveDict([("Host", "h"), ("aCCEPT", "a")]),
    ]
    return [[cid == other, cid != other, cid.__eq__(other)] for other in others]


def scenario_cid_hash_of_instance():
    return hash(CaseInsensitiveDict({"Accept": "a"}))


def scenario_cid_copy_then_change_both():
    cid = CaseInsensitiveDict([("Accept", "a"), ("Host", "h")])
    duplicate = cid.copy()
    duplicate["ACCEPT"] = "b"
    del cid["host"]
    return [repr(cid), repr(duplicate), cid == duplicate, type(duplicate).__name__]


def scenario_cid_copy_of_copy_after_clear():
    cid = CaseInsensitiveDict({"Accept": "a"})
    first = cid.copy()
    cid.clear()
    second = first.copy()
    return [repr(cid), repr(first), repr(second), len(cid), len(second)]


def scenario_cid_lower_items_consumed_twice():
    cid = CaseInsensitiveDict([("Accept", "a"), ("User-Agent", "u")])
    lowered = cid.lower_items()
    return [list(lowered), list(lowered), list(cid.lower_items())]


def scenario_cid_update_with_keywords_and_pairs():
    cid = CaseInsensitiveDict({"Accept": "a"})
    cid.update([("ACCEPT", "b"), ("Host", "h")], Via="v")
    cid.update()
    return [repr(cid), list(cid.lower_items())]


def scenario_cid_setdefault_without_default_value():
    cid = CaseInsensitiveDict()
    result = cid.setdefault("Accept")
    return [result, repr(cid), "ACCEPT" in cid]


def scenario_cid_views_after_changes():
    cid = CaseInsensitiveDict([("b", 2), ("A", 1)])
    keys = cid.keys()
    values = cid.values()
    items = cid.items()
    cid["B"] = 20
    cid["c"] = 3
    return [list(keys), list(values), list(items), len(keys), ("a", 1) in items]


def scenario_cid_truth_value_empty_and_filled():
    return [bool(CaseInsensitiveDict()), bool(CaseInsensitiveDict({"a": 1}))]
