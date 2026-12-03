import io
import os
import zipfile

import pytest

import requests
from requests.compat import is_urllib3_1
from requests.exceptions import UnrewindableBodyError
from requests.structures import CaseInsensitiveDict
from requests.utils import (
    extract_zipped_paths,
    guess_filename,
    iter_slices,
    rewind_body,
    super_len,
    to_key_val_list,
)


class Named:
    def __init__(self, name):
        self.name = name


class LenAttribute:
    len = 7


class LenAttributeWithTell:
    len = 7

    def tell(self):
        return 3


class TellFails(io.BytesIO):
    def tell(self):
        raise OSError("no position")


class SeekFailsOnDemand(io.BytesIO):
    def __init__(self, data, failing):
        super().__init__(data)
        self.failing = failing

    def seek(self, *args):
        if self.failing:
            raise OSError("no seeking")
        return super().seek(*args)


def prepare_post(body):
    return requests.Request("POST", "http://example.com/", data=body).prepare()


@pytest.mark.parametrize(
    "value, expected",
    (
        (b"", 0),
        (b"abc", 3),
        ("", 0),
        ("abc", 3),
        ([1, 2, 3], 3),
        ({"a": 1}, 1),
        (None, 0),
        (5, 0),
    ),
)
def test_super_len_of_sized_and_unsized_values(value, expected):
    assert super_len(value) == expected


def test_super_len_of_text_counts_what_is_sent():
    # urllib3 2 sends text as UTF-8, urllib3 1 leaves it to http.client.
    assert super_len("\xe9") == (1 if is_urllib3_1 else 2)


def test_super_len_of_streams_is_what_remains_to_read():
    stream = io.BytesIO(b"abcdef")
    assert super_len(stream) == 6
    assert stream.read(2) == b"ab"
    assert super_len(stream) == 4
    # Measuring leaves the position where it was.
    assert stream.tell() == 2
    assert stream.read() == b"cdef"
    assert super_len(stream) == 0
    stream.seek(100)
    assert super_len(stream) == 0
    stream.seek(0)
    assert super_len(stream) == 6

    text = io.StringIO("abcd")
    assert super_len(text) == 4
    assert text.read(1) == "a"
    assert super_len(text) == 3
    assert super_len(io.StringIO()) == 0


def test_super_len_uses_a_len_attribute_and_the_position():
    assert super_len(LenAttribute()) == 7
    assert super_len(LenAttributeWithTell()) == 4


def test_super_len_of_files(tmp_path):
    path = tmp_path / "data.bin"
    path.write_bytes(b"0123456789")
    with open(path, "rb") as handle:
        assert super_len(handle) == 10
        assert handle.read(4) == b"0123"
        assert super_len(handle) == 6
        assert handle.read() == b"456789"
        assert super_len(handle) == 0
    empty = tmp_path / "empty.bin"
    empty.write_bytes(b"")
    with open(empty, "rb") as handle:
        assert super_len(handle) == 0


def test_super_len_warns_for_a_file_in_text_mode(tmp_path):
    path = tmp_path / "data.txt"
    path.write_bytes(b"0123456789")
    with open(path, encoding="ascii", newline="") as handle:
        with pytest.warns(DeprecationWarning, match="has been opened in text mode"):
            assert super_len(handle) == 10


@pytest.mark.parametrize(
    "name, expected",
    (
        ("data.txt", "data.txt"),
        (os.path.join("some", "dir", "data.txt"), "data.txt"),
        (b"data.bin", b"data.bin"),
        (os.path.join(b"some", b"data.bin"), b"data.bin"),
        ("<stdin>", None),
        ("<data.txt", None),
        ("data.txt>", None),
        ("", None),
        (b"", None),
        (None, None),
        (5, None),
        (["data.txt"], None),
    ),
)
def test_guess_filename_from_the_name_attribute(name, expected):
    assert guess_filename(Named(name)) == expected


def test_guess_filename_of_files_and_of_objects_without_a_name(tmp_path):
    path = tmp_path / "upload.csv"
    path.write_bytes(b"a,b\n")
    with open(path, "rb") as handle:
        assert guess_filename(handle) == "upload.csv"
    assert guess_filename(io.BytesIO(b"abc")) is None
    assert guess_filename(object()) is None
    assert guess_filename("data.txt") is None


def test_extract_zipped_paths_extracts_a_member_of_an_archive(tmp_path):
    archive = tmp_path / "bundle.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("certs/ca.pem", b"certificate data")
        zipped.writestr("top.txt", b"top level")

    nested = os.path.join(str(archive), "certs", "ca.pem")
    assert not os.path.exists(nested)
    extracted = extract_zipped_paths(nested)
    try:
        assert extracted != nested
        assert os.path.isfile(extracted)
        assert extracted.endswith(".pem")
        with open(extracted, "rb") as handle:
            assert handle.read() == b"certificate data"
    finally:
        if extracted != nested:
            os.remove(extracted)

    top = os.path.join(str(archive), "top.txt")
    extracted = extract_zipped_paths(top)
    try:
        assert extracted != top
        assert extracted.endswith(".txt")
        with open(extracted, "rb") as handle:
            assert handle.read() == b"top level"
    finally:
        if extracted != top:
            os.remove(extracted)


def test_extract_zipped_paths_leaves_other_paths_unchanged(tmp_path):
    archive = tmp_path / "bundle.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("certs/ca.pem", b"certificate data")
    plain = tmp_path / "plain.txt"
    plain.write_bytes(b"not an archive")

    # A path that exists, be it a file, a directory or the archive itself.
    assert extract_zipped_paths(str(plain)) == str(plain)
    assert extract_zipped_paths(str(tmp_path)) == str(tmp_path)
    assert extract_zipped_paths(str(archive)) == str(archive)
    # A member the archive does not hold.
    missing = os.path.join(str(archive), "certs", "other.pem")
    assert extract_zipped_paths(missing) == missing
    # A path below a file that is no archive.
    below_plain = os.path.join(str(plain), "ca.pem")
    assert extract_zipped_paths(below_plain) == below_plain
    # A path of which nothing exists.
    nowhere = os.path.join(str(tmp_path), "no", "such", "ca.pem")
    assert extract_zipped_paths(nowhere) == nowhere


@pytest.mark.parametrize(
    "value, length, expected",
    (
        (b"abcde", 2, [b"ab", b"cd", b"e"]),
        ("abcde", 2, ["ab", "cd", "e"]),
        ("abc", 1, ["a", "b", "c"]),
        ("abc", 3, ["abc"]),
        ("abc", 4, ["abc"]),
        ("abcde", None, ["abcde"]),
        ("abcde", 0, ["abcde"]),
        ("abcde", -3, ["abcde"]),
        ("", 2, []),
        ("", None, []),
        (b"", 0, []),
    ),
)
def test_iter_slices(value, length, expected):
    assert list(iter_slices(value, length)) == expected


def test_iter_slices_is_lazy():
    slices = iter_slices("abcd", 3)
    assert next(slices) == "abc"
    assert next(slices) == "d"
    with pytest.raises(StopIteration):
        next(slices)


def test_to_key_val_list_of_mappings_and_pairs():
    assert to_key_val_list(None) is None
    assert to_key_val_list({"a": 1, "b": 2}) == [("a", 1), ("b", 2)]
    assert to_key_val_list({}) == []
    assert to_key_val_list([("a", 1), ("a", 2)]) == [("a", 1), ("a", 2)]
    assert to_key_val_list((("k", "v"),)) == [("k", "v")]
    assert to_key_val_list(pair for pair in [(1, 2), (3, 4)]) == [(1, 2), (3, 4)]
    assert to_key_val_list(CaseInsensitiveDict({"Accept": "x"})) == [("Accept", "x")]


@pytest.mark.parametrize("value", ("string", b"bytes", True, 3))
def test_to_key_val_list_refuses_what_holds_no_pairs(value):
    with pytest.raises(ValueError) as excinfo:
        to_key_val_list(value)
    assert str(excinfo.value) == "cannot encode objects that are not 2-tuples"


def test_rewind_body_returns_a_stream_to_where_it_was_prepared():
    stream = io.BytesIO(b"abcdef")
    assert stream.read(2) == b"ab"
    prepared = prepare_post(stream)
    assert prepared.body.read() == b"cdef"
    assert prepared.body.read() == b""
    assert rewind_body(prepared) is None
    assert prepared.body.tell() == 2
    assert prepared.body.read() == b"cdef"
    # A second rewind, and one of a body that was not read, do the same.
    assert rewind_body(prepared) is None
    assert rewind_body(prepared) is None
    assert prepared.body.read() == b"cdef"


def test_rewind_body_from_the_start_of_a_stream():
    prepared = prepare_post(io.BytesIO(b"abc"))
    assert prepared.body.read() == b"abc"
    rewind_body(prepared)
    assert prepared.body.tell() == 0
    assert prepared.body.read() == b"abc"


@pytest.mark.parametrize("body", (b"plain bytes", "plain text", None))
def test_rewind_body_refuses_a_body_that_is_no_stream(body):
    prepared = prepare_post(body)
    with pytest.raises(UnrewindableBodyError) as excinfo:
        rewind_body(prepared)
    assert str(excinfo.value) == "Unable to rewind request body for redirect."


def test_rewind_body_refuses_a_stream_whose_position_was_unknown():
    prepared = prepare_post(TellFails(b"abc"))
    with pytest.raises(UnrewindableBodyError) as excinfo:
        rewind_body(prepared)
    assert str(excinfo.value) == "Unable to rewind request body for redirect."


def test_rewind_body_reports_a_stream_that_fails_to_seek():
    failing = []
    prepared = prepare_post(SeekFailsOnDemand(b"abc", failing))
    assert prepared.body.read() == b"abc"
    failing.append("now")
    with pytest.raises(UnrewindableBodyError) as excinfo:
        rewind_body(prepared)
    assert (
        str(excinfo.value)
        == "An error occurred when rewinding request body for redirect."
    )
    # Once the stream seeks again the same request rewinds.
    failing.clear()
    assert rewind_body(prepared) is None
    assert prepared.body.read() == b"abc"
