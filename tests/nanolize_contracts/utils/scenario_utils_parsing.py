import io
import os
import zipfile

import requests
from requests.structures import CaseInsensitiveDict
from requests.utils import (
    default_user_agent,
    extract_zipped_paths,
    get_auth_from_url,
    get_encoding_from_headers,
    get_encodings_from_content,
    guess_filename,
    guess_json_utf,
    iter_slices,
    parse_dict_header,
    parse_header_links,
    prepend_scheme_if_needed,
    requote_uri,
    rewind_body,
    super_len,
    to_key_val_list,
    unquote_header_value,
    unquote_unreserved,
    urldefragauth,
)


class Named:
    def __init__(self, name):
        self.name = name


def scenario_dict_header_digest_challenge():
    return parse_dict_header(
        'realm="me@example.com", qop="auth,auth-int", nonce="abc==", stale=FALSE'
    )


def scenario_dict_header_spaces_around_items():
    return parse_dict_header('  a = 1 ,b="2" ,  c  ')


def scenario_dict_header_single_quotes_and_empty_items():
    return parse_dict_header("a='1', , b=\"\", =c")


def scenario_dict_header_quoted_backslashes():
    return parse_dict_header(r'path="C:\\dir\\file", q="say \"hi\""')


def scenario_unquote_header_value_inner_quotes():
    return [
        unquote_header_value('"a"b"'),
        unquote_header_value("'single'"),
        unquote_header_value('" spaced "'),
        unquote_header_value(r'"\\"', is_filename=True),
        unquote_header_value(r'"\\\\"', is_filename=True),
    ]


def scenario_header_links_github_pagination():
    return parse_header_links(
        '<https://api.example.com/items?page=2>; rel="next", '
        '<https://api.example.com/items?page=9>; rel="last"'
    )


def scenario_header_links_comma_inside_url():
    return parse_header_links("<http://a/x,y>; rel=a, <http://a/z>; rel=b")


def scenario_header_links_quoted_whole_value():
    return parse_header_links("'<http://a/1>; rel=\"x y\"; anchor=#top'")


def scenario_header_links_no_angle_brackets_two_urls():
    return parse_header_links("http://a/1; rel=a, http://a/2; rel=b")


def scenario_header_encoding_charset_variants():
    values = (
        "text/html; charset=UTF-8; boundary=x",
        'text/html; "charset"="utf-8"',
        "text/html;charset = utf-8 ",
        "application/json; charset=",
        "application/problem+json",
        "TEXT/HTML",
        "application/xml; version=1; Charset=latin-1",
        "; charset=ascii",
    )
    return [
        get_encoding_from_headers(CaseInsensitiveDict({"Content-Type": value}))
        for value in values
    ]


def scenario_get_encodings_from_content_html_and_xml_declarations():
    return get_encodings_from_content(
        '<?xml version="1.0" encoding="XML"?>\n'
        "<html><head>\n"
        '<meta http-equiv="Content-Type" content="text/html; charset=PRAGMA">\n'
        "<meta charset=HTML5>\n"
        "</head></html>"
    )


def scenario_get_encodings_from_content_pragma_with_leading_semicolon():
    return get_encodings_from_content("<meta content=';charset=x-sjis'>")


def scenario_guess_json_utf_short_and_mixed_inputs():
    samples = (b"1", b"12", b"\x00", b"1\x00", b"\x001", b"\x00\x00\x001\x00")
    return [guess_json_utf(sample) for sample in samples]


def scenario_guess_json_utf_bom_followed_by_nulls():
    samples = (b"\xff\xfe", b"\xfe\xff", b"\xff\xfe\x00\x00{", b"\xef\xbb\xbf\x00")
    return [guess_json_utf(sample) for sample in samples]


def scenario_unreserved_mixed_escapes():
    return unquote_unreserved("http://h/%7Euser/%2Fa%2fb/%41%42c?q=%3D%26%2d#%5F%5f")


def scenario_unreserved_non_ascii_text():
    return unquote_unreserved("caf\xe9 %c3%a9 %41\xe9")


def scenario_unreserved_invalid_escape_after_valid_ones():
    return unquote_unreserved("%41%42%xy%43")


def scenario_requoted_reserved_and_unsafe_characters():
    return requote_uri("http://h/a b/<c>{d}|e\\f^g`h?x=[1]&y=\"z\"#frag ment")


def scenario_requoted_already_quoted_twice():
    return requote_uri("http://h/%2520%257E%7E%20")


def scenario_requoted_lone_percent_then_invalid_escape():
    return requote_uri("http://h/50%/%ZZ/%7e")


def scenario_requoted_non_ascii_path():
    return requote_uri("http://h/\u65e5\u672c/\xfc?k=\u20ac")


def scenario_scheme_prepended_host_with_query_and_fragment():
    return [
        prepend_scheme_if_needed("example.com/path?a=1&b=2#top", "http"),
        prepend_scheme_if_needed("//example.com", "https"),
        prepend_scheme_if_needed("ftp://example.com/file", "http"),
        prepend_scheme_if_needed("http://example.com:3128", "socks5"),
    ]


def scenario_url_auth_escaped_and_partial_credentials():
    urls = (
        "http://user%20name:p%40ss%2Fword@host/",
        "http://user:pass@host:8080/path?u:p@x",
        "https://:@host",
        "ftp://anonymous:@host",
        "//user:pass@host",
        "user:pass@host",
    )
    return [get_auth_from_url(url) for url in urls]


def scenario_defragauth_urls_with_and_without_scheme():
    urls = (
        "https://user:p%40ss@host:8443/a/b;params?x=1&y=2#section",
        "http://host/#",
        "http://host/path?q#",
        "//host",
        "http://us@er:pa@ss@host/",
    )
    return [urldefragauth(url) for url in urls]


def scenario_default_user_agent_name_with_spaces():
    agent = default_user_agent("my tool")
    return [agent == "my tool/" + requests.__version__, agent.split("/")[0]]


def scenario_slices_length_longer_and_equal():
    return [
        list(iter_slices("abcdefg", 3)),
        list(iter_slices(b"abcdefg", 7)),
        list(iter_slices(b"abcdefg", 100)),
        list(iter_slices("ab", -1)),
        list(iter_slices([1, 2, 3, 4, 5], 2)),
    ]


def scenario_to_key_val_list_string_refused():
    return to_key_val_list("key=value")


def scenario_to_key_val_list_zero_refused():
    return to_key_val_list(0)


def scenario_to_key_val_list_tuples_of_other_lengths():
    return to_key_val_list([("a",), ("b", 1, 2), "cd"])


def scenario_super_len_bytearray_tuple_and_stream_at_end():
    stream = io.BytesIO(b"abcdef")
    stream.seek(0, 2)
    return [
        super_len(bytearray(b"abc")),
        super_len((1, 2)),
        super_len(stream),
        super_len("\u20ac") in (1, 3),
        super_len(io.StringIO("\u20ac\u20ac")),
    ]


def scenario_super_len_text_mode_file(tmp_path):
    path = tmp_path / "text.txt"
    path.write_bytes(b"12345")
    with open(path, encoding="ascii", newline="") as handle:
        handle.read(2)
        return super_len(handle)


def scenario_guess_filename_paths_and_angle_names():
    names = (
        os.path.join("a", "b", "report.final.pdf"),
        "<fdopen>",
        "<",
        ">",
        "name with spaces.txt",
        ".hidden",
    )
    return [guess_filename(Named(name)) for name in names]


def scenario_extract_zipped_paths_member_in_nested_directories(tmp_path):
    archive = tmp_path / "pack.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("a/b/c/cert.crt", b"nested member")
        zipped.writestr("noext", b"no extension")
    shown = []
    for parts in (("a", "b", "c", "cert.crt"), ("noext",), ("a", "b"), ("a", "x.crt")):
        path = os.path.join(str(archive), *parts)
        extracted = extract_zipped_paths(path)
        if extracted == path:
            shown.append("unchanged")
            continue
        with open(extracted, "rb") as handle:
            shown.append([os.path.splitext(extracted)[1], handle.read()])
        os.remove(extracted)
    return shown


def scenario_rewind_body_stream_read_twice():
    stream = io.BytesIO(b"0123456789")
    stream.read(4)
    prepared = requests.Request("PUT", "http://example.com/", data=stream).prepare()
    shown = [prepared.body.read(3)]
    rewind_body(prepared)
    shown.append(prepared.body.read())
    rewind_body(prepared)
    shown.append(prepared.body.tell())
    return shown


def scenario_rewind_body_form_encoded_body():
    prepared = requests.Request(
        "POST", "http://example.com/", data={"key": "value"}
    ).prepare()
    return rewind_body(prepared)


def scenario_rewind_body_request_without_body():
    return rewind_body(requests.Request("GET", "http://example.com/").prepare())
