"""Inputs for the exceptions of requests; the harness records what each one shows."""

import copy
import io
import pickle

import urllib3

import requests
import requests.exceptions
from requests.adapters import HTTPAdapter


def response_for(url, status=404):
    request = requests.Request("GET", url).prepare()
    raw = urllib3.HTTPResponse(
        body=io.BytesIO(b""), status=status, preload_content=False
    )
    return HTTPAdapter().build_response(request, raw)


def show(error):
    """The plain values of an exception of the library."""
    return {
        "type": type(error).__name__,
        "repr": repr(error),
        "str": str(error),
        "args": list(error.args),
        "errno": error.errno,
        "strerror": error.strerror,
        "filename": error.filename,
        "request": repr(error.request),
        "response": repr(error.response),
    }


def show_json(error):
    shown = show(error)
    shown.update(
        msg=error.msg,
        doc=error.doc,
        pos=error.pos,
        lineno=error.lineno,
        colno=error.colno,
    )
    return shown


def scenario_request_exception_no_arguments():
    return show(requests.RequestException())


def scenario_request_exception_single_message():
    return show(requests.RequestException("something broke"))


def scenario_request_exception_empty_message():
    return show(requests.RequestException(""))


def scenario_request_exception_non_string_argument():
    return show(requests.RequestException(42))


def scenario_request_exception_errno_and_strerror():
    return show(requests.RequestException(2, "No such thing"))


def scenario_request_exception_errno_strerror_and_filename():
    return show(requests.RequestException(2, "No such thing", "name.txt"))


def scenario_http_error_two_string_arguments():
    return show(requests.HTTPError("first", "second"))


def scenario_http_error_wrapping_another_exception():
    return show(requests.HTTPError(ValueError("inner")))


def scenario_connection_error_request_keyword_string():
    return show(requests.ConnectionError("down", request="GET /"))


def scenario_http_error_response_keyword_without_request_attribute():
    return show(requests.HTTPError("odd", response="not a response"))


def scenario_http_error_response_keyword_only():
    return show(requests.HTTPError(response=response_for("http://example.com/a")))


def scenario_http_error_response_with_request():
    error = requests.HTTPError("404", response=response_for("http://example.com/a"))
    return [show(error), error.request.method, error.request.url]


def scenario_http_error_empty_string_request_with_response():
    error = requests.HTTPError(
        "404", request="", response=response_for("http://example.com/a")
    )
    return show(error)


def scenario_http_error_zero_request_with_response():
    error = requests.HTTPError(
        "404", request=0, response=response_for("http://example.com/a")
    )
    return show(error)


def scenario_http_error_string_request_with_response():
    error = requests.HTTPError(
        "404", request="mine", response=response_for("http://example.com/a")
    )
    return show(error)


def scenario_http_error_empty_response_object():
    return show(requests.HTTPError("no request", response=requests.Response()))


def scenario_retry_error_request_and_response_both_none():
    return show(requests.exceptions.RetryError("gave up", request=None, response=None))


def scenario_every_class_made_with_one_message():
    classes = [
        requests.exceptions.RequestException,
        requests.exceptions.InvalidJSONError,
        requests.exceptions.HTTPError,
        requests.exceptions.ConnectionError,
        requests.exceptions.ProxyError,
        requests.exceptions.SSLError,
        requests.exceptions.Timeout,
        requests.exceptions.ConnectTimeout,
        requests.exceptions.ReadTimeout,
        requests.URLRequired,
        requests.exceptions.TooManyRedirects,
        requests.exceptions.MissingSchema,
        requests.exceptions.InvalidSchema,
        requests.exceptions.InvalidURL,
        requests.exceptions.InvalidHeader,
        requests.exceptions.InvalidProxyURL,
        requests.exceptions.ChunkedEncodingError,
        requests.exceptions.ContentDecodingError,
        requests.exceptions.RetryError,
        requests.exceptions.UnrewindableBodyError,
    ]
    return [show(cls("boom")) for cls in classes]


def scenario_connect_timeout_instance_ancestor_names():
    error = requests.ConnectTimeout("slow")
    return [cls.__name__ for cls in type(error).__mro__]


def scenario_invalid_proxy_url_instance_ancestor_names():
    error = requests.exceptions.InvalidProxyURL("bad proxy")
    return [cls.__name__ for cls in type(error).__mro__]


def scenario_content_decoding_error_instance_ancestor_names():
    error = requests.exceptions.ContentDecodingError("bad gzip")
    return [cls.__name__ for cls in type(error).__mro__]


def scenario_json_decode_error_instance_ancestor_names():
    error = requests.JSONDecodeError("Expecting value", "x", 0)
    return [cls.__name__ for cls in type(error).__mro__]


def scenario_http_error_pickled_and_restored():
    return show(pickle.loads(pickle.dumps(requests.HTTPError("404 Client Error"))))


def scenario_request_exception_errno_pair_pickled_and_restored():
    error = requests.RequestException(2, "No such thing")
    return show(pickle.loads(pickle.dumps(error)))


def scenario_connect_timeout_with_string_request_pickled_and_restored():
    error = requests.ConnectTimeout("slow", request="GET /")
    return show(pickle.loads(pickle.dumps(error)))


def scenario_read_timeout_with_string_request_copied():
    error = requests.ReadTimeout("slow", request="GET /")
    return [show(copy.copy(error)), show(copy.deepcopy(error))]


def scenario_json_decode_error_single_line_document():
    return show_json(requests.exceptions.JSONDecodeError("Extra data", "{}{}", 2))


def scenario_json_decode_error_multiline_document():
    return show_json(requests.JSONDecodeError("Expecting value", '{\n "a": }', 8))


def scenario_json_decode_error_empty_document():
    return show_json(requests.JSONDecodeError("Expecting value", "", 0))


def scenario_json_decode_error_empty_message():
    return show_json(requests.JSONDecodeError("", "abc", 1))


def scenario_json_decode_error_position_past_the_end():
    return show_json(requests.JSONDecodeError("Unterminated", "ab", 5))


def scenario_json_decode_error_position_right_after_newline():
    return show_json(requests.JSONDecodeError("Expecting value", "[\n\n]", 2))


def scenario_json_decode_error_with_string_request_keyword():
    return show_json(requests.JSONDecodeError("Extra data", "{}{}", 2, request="GET /"))


def scenario_json_decode_error_with_response_keyword():
    response = response_for("http://example.com/data.json", status=200)
    error = requests.JSONDecodeError("Extra data", "{}{}", 2, response=response)
    return [show_json(error), error.request.url]


def scenario_json_decode_error_reduce_result():
    error = requests.exceptions.JSONDecodeError("Extra data", "{}{}", 2)
    reduced = error.__reduce__()
    return [reduced[0].__name__, list(reduced[1]), len(reduced)]


def scenario_json_decode_error_pickled_and_restored():
    error = requests.exceptions.JSONDecodeError("Extra data", "{}{}", 2)
    return show_json(pickle.loads(pickle.dumps(error)))


def scenario_json_decode_error_with_string_request_pickled_and_restored():
    error = requests.JSONDecodeError("Extra data", "{}{}", 2, request="GET /")
    return show_json(pickle.loads(pickle.dumps(error)))


def scenario_json_decode_error_with_response_pickled_and_restored():
    response = response_for("http://example.com/data.json", status=200)
    error = requests.JSONDecodeError("Extra data", "{}{}", 2, response=response)
    return show_json(pickle.loads(pickle.dumps(error)))


def scenario_json_decode_error_copied():
    error = requests.JSONDecodeError("Expecting value", '{\n "a": }', 8)
    return [show_json(copy.copy(error)), show_json(copy.deepcopy(error))]
