"""Behavior of requests.structures.CaseInsensitiveDict through its public interface."""

from collections.abc import Mapping, MutableMapping

import pytest

from requests.structures import CaseInsensitiveDict


def test_empty_construction_without_arguments_and_with_none():
    for cid in (CaseInsensitiveDict(), CaseInsensitiveDict(None)):
        assert len(cid) == 0
        assert list(cid) == []
        assert list(cid.items()) == []
        assert list(cid.lower_items()) == []
        assert repr(cid) == "{}"
        assert cid == {}
        assert "anything" not in cid


def test_is_a_mutable_mapping():
    cid = CaseInsensitiveDict({"Accept": "text/html"})
    assert isinstance(cid, MutableMapping)
    assert isinstance(cid, Mapping)


def test_construction_from_mapping_keeps_keys_values_and_order():
    cid = CaseInsensitiveDict({"Zeta": 1, "alpha": 2, "MID": 3})
    assert len(cid) == 3
    assert list(cid) == ["Zeta", "alpha", "MID"]
    assert list(cid.items()) == [("Zeta", 1), ("alpha", 2), ("MID", 3)]
    assert list(cid.values()) == [1, 2, 3]


def test_construction_from_iterable_of_pairs_keeps_order():
    cid = CaseInsensitiveDict([("Zeta", 1), ("alpha", 2)])
    assert list(cid.items()) == [("Zeta", 1), ("alpha", 2)]
    cid = CaseInsensitiveDict(iter((("b", "x"), ("A", "y"))))
    assert list(cid.items()) == [("b", "x"), ("A", "y")]


def test_construction_from_keyword_arguments_only():
    cid = CaseInsensitiveDict(Accept="text/html", HOST="example.org")
    assert list(cid.items()) == [("Accept", "text/html"), ("HOST", "example.org")]
    assert cid["accept"] == "text/html"
    assert cid["host"] == "example.org"


def test_construction_from_data_and_keyword_arguments_together():
    cid = CaseInsensitiveDict({"Accept": "text/html"}, Host="example.org")
    assert len(cid) == 2
    assert list(cid.items()) == [("Accept", "text/html"), ("Host", "example.org")]
    cid = CaseInsensitiveDict([("Accept", "text/html")], Host="example.org")
    assert list(cid.items()) == [("Accept", "text/html"), ("Host", "example.org")]


def test_construction_from_another_case_insensitive_dict_keeps_key_case():
    source = CaseInsensitiveDict([("Content-Type", "a"), ("x-TOKEN", "b")])
    cid = CaseInsensitiveDict(source)
    assert list(cid.items()) == [("Content-Type", "a"), ("x-TOKEN", "b")]
    assert cid["CONTENT-TYPE"] == "a"
    cid["new"] = "c"
    assert "new" not in source
    assert len(source) == 2


def test_construction_does_not_change_the_given_mapping():
    data = {"Accept": "text/html"}
    cid = CaseInsensitiveDict(data)
    cid["ACCEPT"] = "changed"
    cid["Other"] = "x"
    assert data == {"Accept": "text/html"}


@pytest.mark.parametrize(
    "key", ("content-type", "CONTENT-TYPE", "Content-Type", "cOnTeNt-TyPe")
)
def test_getitem_ignores_case_of_the_key(key):
    cid = CaseInsensitiveDict({"Content-Type": "application/json"})
    assert cid[key] == "application/json"


def test_getitem_of_a_missing_key_raises_key_error():
    cid = CaseInsensitiveDict({"Accept": "text/html"})
    with pytest.raises(KeyError):
        cid["Missing"]
    with pytest.raises(KeyError):
        CaseInsensitiveDict()["accept"]
    # A key that only shares a prefix with a stored key is not found.
    with pytest.raises(KeyError):
        cid["Accep"]


def test_setitem_replaces_value_and_remembers_last_key_case():
    cid = CaseInsensitiveDict()
    cid["content-length"] = "1"
    assert list(cid.items()) == [("content-length", "1")]
    cid["Content-Length"] = "2"
    assert len(cid) == 1
    assert list(cid.items()) == [("Content-Length", "2")]
    assert cid["CONTENT-LENGTH"] == "2"
    assert repr(cid) == "{'Content-Length': '2'}"


def test_setitem_on_existing_key_keeps_its_position():
    cid = CaseInsensitiveDict([("first", 1), ("second", 2), ("third", 3)])
    cid["SECOND"] = 20
    assert list(cid.items()) == [("first", 1), ("SECOND", 20), ("third", 3)]
    assert list(cid.lower_items()) == [("first", 1), ("second", 20), ("third", 3)]


def test_setitem_of_a_new_key_appends_it():
    cid = CaseInsensitiveDict([("first", 1)])
    cid["Second"] = 2
    cid["THIRD"] = 3
    assert list(cid) == ["first", "Second", "THIRD"]
    assert len(cid) == 3


def test_values_of_any_kind_are_stored_as_given():
    marker = object()
    cid = CaseInsensitiveDict()
    cid["none"] = None
    cid["list"] = [1, 2]
    cid["bytes"] = b"raw"
    cid["obj"] = marker
    assert cid["NONE"] is None
    assert cid["List"] == [1, 2]
    assert cid["BYTES"] == b"raw"
    assert cid["OBJ"] == marker
    # A stored None is a value: the key is present and get() does not fall back.
    assert "None" in cid
    assert cid.get("NONE", "fallback") is None
    assert len(cid) == 4


def test_empty_string_is_a_valid_key():
    cid = CaseInsensitiveDict()
    cid[""] = "empty"
    assert "" in cid
    assert cid[""] == "empty"
    assert list(cid.items()) == [("", "empty")]
    del cid[""]
    assert len(cid) == 0


def test_non_ascii_keys_are_matched_by_their_lowercase_form():
    cid = CaseInsensitiveDict({"X-Über": "1"})
    assert cid["x-über"] == "1"
    assert "X-ÜBER" in cid
    assert list(cid.lower_items()) == [("x-über", "1")]
    assert list(cid) == ["X-Über"]


def test_keys_differing_in_more_than_case_are_distinct():
    cid = CaseInsensitiveDict({"Content-Type": "a", "Content_Type": "b"})
    cid["content-type "] = "c"
    assert len(cid) == 3
    assert cid["CONTENT-TYPE"] == "a"
    assert cid["CONTENT_TYPE"] == "b"
    assert cid["CONTENT-TYPE "] == "c"


def test_delitem_ignores_case_and_removes_only_that_key():
    cid = CaseInsensitiveDict([("Accept", "a"), ("Host", "h"), ("Via", "v")])
    del cid["HOST"]
    assert list(cid.items()) == [("Accept", "a"), ("Via", "v")]
    assert len(cid) == 2
    assert "host" not in cid
    with pytest.raises(KeyError):
        cid["Host"]


def test_delitem_of_a_missing_key_raises_key_error_and_changes_nothing():
    cid = CaseInsensitiveDict({"Accept": "a"})
    with pytest.raises(KeyError):
        del cid["Host"]
    assert list(cid.items()) == [("Accept", "a")]
    with pytest.raises(KeyError):
        del CaseInsensitiveDict()["Accept"]


def test_delete_twice_then_set_again():
    cid = CaseInsensitiveDict([("Accept", "a"), ("Host", "h")])
    del cid["accept"]
    with pytest.raises(KeyError):
        del cid["ACCEPT"]
    assert list(cid) == ["Host"]
    # A key that is set again after its removal goes to the end, in its new case.
    cid["aCCEPT"] = "again"
    assert list(cid.items()) == [("Host", "h"), ("aCCEPT", "again")]
    assert len(cid) == 2


def test_len_counts_distinct_keys_through_a_sequence_of_changes():
    cid = CaseInsensitiveDict()
    assert len(cid) == 0
    cid["a"] = 1
    assert len(cid) == 1
    cid["A"] = 2
    assert len(cid) == 1
    cid["b"] = 3
    assert len(cid) == 2
    del cid["B"]
    assert len(cid) == 1
    cid.clear()
    assert len(cid) == 0
    assert list(cid) == []


def test_iter_yields_keys_in_the_case_last_set_and_in_insertion_order():
    cid = CaseInsensitiveDict()
    cid["b-Key"] = 1
    cid["A-key"] = 2
    cid["B-KEY"] = 3
    iterator = iter(cid)
    assert next(iterator) == "B-KEY"
    assert next(iterator) == "A-key"
    with pytest.raises(StopIteration):
        next(iterator)
    assert list(cid.keys()) == ["B-KEY", "A-key"]


def test_lower_items_yields_lowercase_keys_with_values_in_order():
    cid = CaseInsensitiveDict([("Accept", "application/json"), ("user-Agent", "X")])
    lowered = cid.lower_items()
    assert next(lowered) == ("accept", "application/json")
    assert next(lowered) == ("user-agent", "X")
    with pytest.raises(StopIteration):
        next(lowered)
    # Values keep their case; only keys are lowered.
    assert dict(cid.lower_items()) == {
        "accept": "application/json",
        "user-agent": "X",
    }
    # The original keys are left as they were.
    assert list(cid) == ["Accept", "user-Agent"]


def test_lower_items_follows_later_changes():
    cid = CaseInsensitiveDict({"Accept": "a"})
    assert list(cid.lower_items()) == [("accept", "a")]
    cid["ACCEPT"] = "b"
    cid["Host"] = "h"
    assert list(cid.lower_items()) == [("accept", "b"), ("host", "h")]
    del cid["accept"]
    assert list(cid.lower_items()) == [("host", "h")]


def test_equality_ignores_key_case_and_order():
    left = CaseInsensitiveDict([("Accept", "a"), ("HOST", "h")])
    right = CaseInsensitiveDict([("host", "h"), ("ACCEPT", "a")])
    assert left == right
    assert right == left
    assert not (left != right)
    assert left == {"accept": "a", "Host": "h"}
    assert {"accept": "a", "Host": "h"} == left


def test_equality_compares_values_case_sensitively():
    cid = CaseInsensitiveDict({"Accept": "Value"})
    assert cid != {"Accept": "value"}
    assert cid != CaseInsensitiveDict({"accept": "VALUE"})
    assert cid == {"ACCEPT": "Value"}


def test_inequality_when_keys_or_sizes_differ():
    cid = CaseInsensitiveDict({"Accept": "a", "Host": "h"})
    assert cid != {"Accept": "a"}
    assert cid != {"Accept": "a", "Host": "h", "Via": "v"}
    assert cid != {"Accept": "a", "Hosts": "h"}
    assert cid != {}
    assert CaseInsensitiveDict() != cid
    assert CaseInsensitiveDict() == CaseInsensitiveDict()


@pytest.mark.parametrize(
    "other",
    (None, 1, "Accept", [("Accept", "a")], (("Accept", "a"),), {"Accept"}),
)
def test_equality_with_a_non_mapping_is_false(other):
    cid = CaseInsensitiveDict({"Accept": "a"})
    assert (cid == other) is False
    assert (cid != other) is True
    # The method itself declines the comparison instead of answering it.
    assert cid.__eq__(other) == NotImplemented


def test_eq_method_returns_booleans_for_mappings():
    cid = CaseInsensitiveDict({"Accept": "a"})
    assert cid.__eq__({"ACCEPT": "a"}) is True
    assert cid.__eq__({"ACCEPT": "b"}) is False
    assert cid.__eq__({}) is False


def test_copy_has_same_items_key_case_and_order():
    cid = CaseInsensitiveDict([("Accept", "a"), ("user-Agent", "u")])
    cid["ACCEPT"] = "b"
    duplicate = cid.copy()
    assert isinstance(duplicate, CaseInsensitiveDict)
    assert list(duplicate.items()) == [("ACCEPT", "b"), ("user-Agent", "u")]
    assert duplicate["accept"] == "b"
    assert duplicate == cid
    assert repr(duplicate) == "{'ACCEPT': 'b', 'user-Agent': 'u'}"


def test_copy_is_independent_in_both_directions():
    cid = CaseInsensitiveDict({"Accept": "a", "Host": "h"})
    duplicate = cid.copy()
    duplicate["ACCEPT"] = "changed"
    del duplicate["host"]
    duplicate["New"] = "n"
    assert list(cid.items()) == [("Accept", "a"), ("Host", "h")]
    cid["Via"] = "v"
    del cid["accept"]
    assert list(duplicate.items()) == [("ACCEPT", "changed"), ("New", "n")]


def test_copy_of_an_empty_dict_is_empty_and_usable():
    duplicate = CaseInsensitiveDict().copy()
    assert len(duplicate) == 0
    assert repr(duplicate) == "{}"
    duplicate["Key"] = 1
    assert duplicate["KEY"] == 1


def test_copy_shares_the_stored_values():
    shared = ["x"]
    cid = CaseInsensitiveDict({"Key": shared})
    duplicate = cid.copy()
    shared.append("y")
    assert duplicate["key"] == ["x", "y"]
    assert cid["key"] == ["x", "y"]


def test_repr_is_that_of_a_dict_with_the_keys_as_last_set():
    cid = CaseInsensitiveDict()
    assert repr(cid) == "{}"
    cid["Accept"] = "application/json"
    assert repr(cid) == "{'Accept': 'application/json'}"
    cid["count"] = 3
    cid["none"] = None
    assert repr(cid) == "{'Accept': 'application/json', 'count': 3, 'none': None}"
    cid["ACCEPT"] = b"x"
    assert repr(cid) == "{'ACCEPT': b'x', 'count': 3, 'none': None}"
    del cid["Count"]
    assert repr(cid) == "{'ACCEPT': b'x', 'none': None}"
    assert str(cid) == "{'ACCEPT': b'x', 'none': None}"


def test_get_and_contains_follow_set_and_delete():
    cid = CaseInsensitiveDict()
    assert cid.get("Accept") is None
    assert cid.get("Accept", 5) == 5
    cid["Accept"] = "a"
    assert cid.get("ACCEPT") == "a"
    assert cid.get("accept", 5) == "a"
    assert "aCCEPT" in cid
    del cid["ACCEPT"]
    assert cid.get("Accept") is None
    assert "Accept" not in cid


def test_pop_ignores_case_and_honours_default():
    cid = CaseInsensitiveDict([("Accept", "a"), ("Host", "h")])
    assert cid.pop("ACCEPT") == "a"
    assert list(cid.items()) == [("Host", "h")]
    assert cid.pop("accept", "gone") == "gone"
    with pytest.raises(KeyError):
        cid.pop("accept")
    assert cid.pop("host") == "h"
    assert len(cid) == 0


def test_setdefault_keeps_existing_key_case_and_adds_missing_key():
    cid = CaseInsensitiveDict({"Accept": "a"})
    assert cid.setdefault("ACCEPT", "other") == "a"
    assert list(cid.items()) == [("Accept", "a")]
    assert cid.setdefault("Host", "h") == "h"
    assert list(cid.items()) == [("Accept", "a"), ("Host", "h")]


def test_update_with_pairs_keywords_and_another_case_insensitive_dict():
    cid = CaseInsensitiveDict([("Accept", "a"), ("Host", "h")])
    cid.update([("HOST", "h2")])
    assert list(cid.items()) == [("Accept", "a"), ("HOST", "h2")]
    cid.update(accept="a2", Via="v")
    assert list(cid.items()) == [("accept", "a2"), ("HOST", "h2"), ("Via", "v")]
    cid.update(CaseInsensitiveDict({"VIA": "v2", "Extra": "e"}))
    assert list(cid.items()) == [
        ("accept", "a2"),
        ("HOST", "h2"),
        ("VIA", "v2"),
        ("Extra", "e"),
    ]
    cid.update({})
    assert len(cid) == 4


def test_clear_empties_and_dict_stays_usable():
    cid = CaseInsensitiveDict({"Accept": "a", "Host": "h"})
    cid.clear()
    assert len(cid) == 0
    assert repr(cid) == "{}"
    assert "accept" not in cid
    cid["ACCEPT"] = "b"
    assert list(cid.items()) == [("ACCEPT", "b")]


def test_two_instances_do_not_share_state():
    first = CaseInsensitiveDict()
    second = CaseInsensitiveDict()
    first["Key"] = 1
    assert len(second) == 0
    assert "key" not in second
    assert first != second
