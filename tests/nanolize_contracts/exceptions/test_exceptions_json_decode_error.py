"""JSONDecodeError of requests: what it keeps, how it reads, pickles and copies."""

import copy
import io
import json
import pickle

import pytest
import urllib3

import requests
import requests.compat
import requests.exceptions
from requests.adapters import HTTPAdapter

DOC = '{"responseCode":["706"],"data":null}{"responseCode":["706"],"data":null}'


def response_for(url):
    request = requests.Request("GET", url).prepare()
    raw = urllib3.HTTPResponse(body=io.BytesIO(b""), status=200, preload_content=False)
    return HTTPAdapter().build_response(request, raw)


def test_keeps_message_document_and_position():
    error = requests.exceptions.JSONDecodeError("Extra data", DOC, 36)
    assert error.msg == "Extra data"
    assert error.doc == DOC
    assert error.pos == 36
    assert error.lineno == 1
    assert error.colno == 37


def test_message_of_the_json_error_is_the_only_argument():
    error = requests.exceptions.JSONDecodeError("Extra data", DOC, 36)
    assert str(error) == "Extra data: line 1 column 37 (char 36)"
    assert error.args == ("Extra data: line 1 column 37 (char 36)",)
    assert repr(error) == "JSONDecodeError('Extra data: line 1 column 37 (char 36)')"
    # The arguments of the json error are not read as errno and strerror.
    assert error.errno is None
    assert error.strerror is None


def test_line_and_column_in_a_document_of_several_lines():
    error = requests.JSONDecodeError("Expecting value", '{\n "a": }', 8)
    assert error.lineno == 2
    assert error.colno == 7
    assert str(error) == "Expecting value: line 2 column 7 (char 8)"


def test_empty_document_at_position_zero():
    error = requests.JSONDecodeError("Expecting value", "", 0)
    assert error.doc == ""
    assert error.pos == 0
    assert error.lineno == 1
    assert error.colno == 1
    assert str(error) == "Expecting value: line 1 column 1 (char 0)"


def test_request_and_response_default_to_none():
    error = requests.JSONDecodeError("Expecting value", "x", 0)
    assert error.request is None
    assert error.response is None


def test_request_keyword_is_kept():
    request = requests.Request("GET", "http://example.com/data.json")
    error = requests.JSONDecodeError("Expecting value", "x", 0, request=request)
    assert error.request == request
    assert error.response is None
    assert error.args == ("Expecting value: line 1 column 1 (char 0)",)


def test_response_keyword_is_kept_and_gives_its_request():
    response = response_for("http://example.com/data.json")
    error = requests.JSONDecodeError("Expecting value", "x", 0, response=response)
    assert error.response == response
    assert error.request == response.request
    assert error.request.url == "http://example.com/data.json"
    assert error.msg == "Expecting value"
    assert error.doc == "x"
    assert error.pos == 0


def test_error_of_the_json_module_wrapped_as_the_library_wraps_it():
    with pytest.raises(json.JSONDecodeError) as caught:
        json.loads('{"a": 1,}')
    original = caught.value
    error = requests.JSONDecodeError(original.msg, original.doc, original.pos)
    assert str(error) == str(original)
    assert (error.msg, error.doc, error.pos) == (
        original.msg,
        '{"a": 1,}',
        original.pos,
    )
    assert (error.lineno, error.colno) == (original.lineno, original.colno)


@pytest.mark.parametrize(
    "catcher",
    [
        requests.exceptions.JSONDecodeError,
        requests.JSONDecodeError,
        requests.exceptions.InvalidJSONError,
        requests.RequestException,
        requests.compat.JSONDecodeError,
        json.JSONDecodeError,
        ValueError,
        OSError,
    ],
)
def test_is_caught_as_json_error_and_as_request_exception(catcher):
    with pytest.raises(catcher) as caught:
        raise requests.exceptions.JSONDecodeError("Extra data", "{}{}", 2)
    assert str(caught.value) == "Extra data: line 1 column 3 (char 2)"


def test_arguments_of_the_json_error_are_required():
    with pytest.raises(TypeError):
        requests.exceptions.JSONDecodeError()
    with pytest.raises(TypeError):
        requests.exceptions.JSONDecodeError("Extra data")
    with pytest.raises(TypeError):
        requests.exceptions.JSONDecodeError("Extra data", "{}{}")


def test_unknown_keyword_is_rejected():
    with pytest.raises(TypeError):
        requests.exceptions.JSONDecodeError("Extra data", "{}{}", 2, status=500)


def test_reduce_gives_the_class_and_the_three_arguments_of_the_json_error():
    error = requests.exceptions.JSONDecodeError("Extra data", DOC, 36)
    assert error.__reduce__() == (
        requests.exceptions.JSONDecodeError,
        ("Extra data", DOC, 36),
    )


def test_reduce_rebuilds_an_equal_error():
    error = requests.JSONDecodeError("Expecting value", '{\n "a": }', 8)
    factory, arguments = error.__reduce__()[:2]
    rebuilt = factory(*arguments)
    assert isinstance(rebuilt, requests.exceptions.JSONDecodeError)
    assert repr(rebuilt) == repr(error)
    assert (rebuilt.msg, rebuilt.doc, rebuilt.pos) == (
        "Expecting value",
        '{\n "a": }',
        8,
    )
    assert (rebuilt.lineno, rebuilt.colno) == (2, 7)


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
def test_pickle_round_trip_keeps_every_field(protocol):
    error = requests.exceptions.JSONDecodeError("Extra data", DOC, 36)
    restored = pickle.loads(pickle.dumps(error, protocol))
    assert isinstance(restored, requests.exceptions.JSONDecodeError)
    assert isinstance(restored, requests.RequestException)
    assert repr(restored) == "JSONDecodeError('Extra data: line 1 column 37 (char 36)')"
    assert str(restored) == "Extra data: line 1 column 37 (char 36)"
    assert restored.args == ("Extra data: line 1 column 37 (char 36)",)
    assert restored.msg == "Extra data"
    assert restored.doc == DOC
    assert restored.pos == 36
    assert restored.lineno == 1
    assert restored.colno == 37
    assert restored.request is None
    assert restored.response is None


def test_pickle_round_trip_twice_gives_the_same_error():
    error = requests.JSONDecodeError("Expecting value", '{\n "a": }', 8)
    once = pickle.loads(pickle.dumps(error))
    twice = pickle.loads(pickle.dumps(once))
    for restored in (once, twice):
        assert repr(restored) == repr(error)
        assert (restored.msg, restored.doc, restored.pos) == (
            "Expecting value",
            '{\n "a": }',
            8,
        )
        assert (restored.lineno, restored.colno) == (2, 7)
    assert pickle.dumps(once) == pickle.dumps(twice)


def test_copy_keeps_every_field():
    error = requests.exceptions.JSONDecodeError("Extra data", "{}{}", 2)
    for duplicate in (copy.copy(error), copy.deepcopy(error)):
        assert isinstance(duplicate, requests.exceptions.JSONDecodeError)
        assert str(duplicate) == "Extra data: line 1 column 3 (char 2)"
        assert repr(duplicate) == repr(error)
        assert duplicate.msg == "Extra data"
        assert duplicate.doc == "{}{}"
        assert duplicate.pos == 2
        assert (duplicate.lineno, duplicate.colno) == (1, 3)
