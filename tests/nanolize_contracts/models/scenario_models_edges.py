"""Inputs at the edges of preparing a request and reading a response."""

import io

import requests


def prepared(*args, **kwargs):
    return requests.Request(*args, **kwargs).prepare()


def response(body=b"", status=200, encoding=None):
    r = requests.Response()
    r.status_code = status
    r.raw = io.BytesIO(body)
    r.encoding = encoding
    return r


def scenario_url_without_scheme():
    return prepared("GET", "localhost/path")


def scenario_url_with_port_query_and_fragment():
    p = prepared("GET", "http://example.com:8080/a?b=1#frag", params={"c": "2 3"})
    return [p.url, p.path_url]


def scenario_url_params_with_empty_and_none_values():
    return prepared("GET", "http://example.com", params={"a": "", "b": None}).url


def scenario_url_params_bytes_keys_and_values():
    return prepared("GET", "http://example.com", params={b"k": b"v", "n": 1}).url


def scenario_url_unicode_path_and_query():
    return prepared("GET", "http://example.com/é?q=ü").url


def scenario_url_already_quoted_path():
    return prepared("GET", "http://example.com/a%20b%2Fc?x=%7E").url


def scenario_url_integer_instead_of_string():
    return prepared("GET", 42)


def scenario_method_none():
    p = prepared(None, "http://example.com")
    return [repr(p), p.method, sorted(p.headers.items())]


def scenario_method_lowercase_delete_without_body():
    p = prepared("delete", "http://example.com")
    return [repr(p), sorted(p.headers.items())]


def scenario_header_value_with_newline():
    return prepared("GET", "http://example.com", headers={"X": "a\nb"})


def scenario_header_value_integer():
    return prepared("GET", "http://example.com", headers={"X": 1})


def scenario_header_name_with_colon():
    return prepared("GET", "http://example.com", headers={"X:": "1"})


def scenario_data_dict_with_none_and_list_values():
    p = prepared("POST", "http://example.com", data={"a": None, "b": [1, "x y"]})
    return [p.body, sorted(p.headers.items())]


def scenario_data_empty_dict_and_json():
    p = prepared("POST", "http://example.com", data={}, json={"a": 1})
    return [p.body, sorted(p.headers.items())]


def scenario_data_bytes():
    p = prepared("POST", "http://example.com", data=b"\x00\x01")
    return [p.body, sorted(p.headers.items())]


def scenario_json_none_without_data():
    p = prepared("POST", "http://example.com", json=None)
    return [p.body, sorted(p.headers.items())]


def scenario_json_nested_unicode():
    p = prepared("PUT", "http://example.com", json={"k": ["é", None, 1.5, True]})
    return [p.body, sorted(p.headers.items())]


def scenario_json_infinity():
    return prepared("POST", "http://example.com", json={"x": float("inf")})


def scenario_json_unserializable_object():
    return prepared("POST", "http://example.com", json={"x": {1, 2}})


def scenario_files_with_string_data():
    return prepared("POST", "http://example.com", data="x", files={"f": "c"})


def scenario_files_with_stream_data():
    return prepared(
        "POST", "http://example.com", data=io.BytesIO(b"x"), files={"f": "c"}
    )


def scenario_files_three_part_tuple_body_without_boundary():
    p = prepared(
        "POST",
        "http://example.com",
        data=[("k", "v"), ("k", "w")],
        files={"f": ("n.txt", "text", "text/plain")},
    )
    boundary = p.headers["Content-Type"].split("boundary=")[1].encode("ascii")
    return [p.body.replace(boundary, b"BOUNDARY"), p.headers["Content-Length"]]


def scenario_auth_in_url_user_only():
    p = prepared("GET", "http://user@example.com/")
    return [p.url, sorted(p.headers.items())]


def scenario_cookies_dict_with_existing_cookie_header():
    p = prepared(
        "GET", "http://example.com", headers={"Cookie": "x=y"}, cookies={"a": "b"}
    )
    return sorted(p.headers.items())


def scenario_hooks_unknown_event():
    return requests.Request("GET", "http://example.com", hooks={"bogus": len})


def scenario_copy_of_unprepared_request():
    c = requests.PreparedRequest().copy()
    return [repr(c), c.method, c.url, c.headers, c.body]


def scenario_response_status_boundaries():
    result = []
    for status in (100, 399, 400, 499, 500, 599, 600):
        r = response(status=status)
        r.reason = "R"
        r.url = "http://x/"
        try:
            r.raise_for_status()
            result.append([status, r.ok, None])
        except requests.HTTPError as error:
            result.append([status, r.ok, str(error)])
    return result


def scenario_response_reason_latin1_bytes():
    r = response(status=500)
    r.reason = "é".encode("latin-1")
    r.url = None
    return r.raise_for_status()


def scenario_response_json_empty_body():
    return response(b"").json()


def scenario_response_json_trailing_data():
    return response(b'{"a": 1} x').json()


def scenario_response_json_utf8_bom():
    return response(b'\xef\xbb\xbf{"a": 1}').json()


def scenario_response_json_utf32():
    return response('{"a": "é"}'.encode("utf-32")).json()


def scenario_response_json_short_body():
    return response(b"[1]").json()


def scenario_response_text_with_unknown_encoding():
    return response(b"abc \xff", encoding="no-such-codec").text


def scenario_response_text_invalid_bytes_for_encoding():
    return response(b"abc \xff", encoding="utf-8").text


def scenario_response_iter_content_chunk_size_string():
    return response(b"abc").iter_content("2")


def scenario_response_iter_content_twice():
    r = response(b"abcdef")
    first = list(r.iter_content(4))
    return [first, list(r.iter_content(4))]


def scenario_response_content_after_partial_iteration():
    r = response(b"abcdef")
    iterator = r.iter_content(4)
    return [next(iterator), r.content, list(iterator)]


def scenario_lines_with_delimiter_split_across_chunks():
    return list(response(b"a\r\nb\r\nc").iter_lines(chunk_size=2, delimiter=b"\r\n"))


def scenario_lines_with_blank_and_trailing_newline():
    return list(response(b"a\n\nb\n").iter_lines(chunk_size=1))


def scenario_lines_decoded_without_encoding():
    return list(response(b"a\nb").iter_lines(decode_unicode=True))


def scenario_response_links_several_relations():
    r = response()
    r.headers = {
        "link": '<http://a/1>; rel="next", <http://a/9>; rel="last"; type="x", <>'
    }
    return r.links


def scenario_response_close_twice():
    r = response(b"abc")
    raw = r.raw
    return [r.close(), r.close(), raw.closed]


def scenario_response_pickled_state_keys():
    r = response(b"abc", status=200, encoding="ascii")
    state = r.__getstate__()
    return [sorted(state), state["status_code"], state["encoding"], r.content]
