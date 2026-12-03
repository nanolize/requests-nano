import warnings

import pytest

import requests
from requests.compat import cookielib
from requests.cookies import RequestsCookieJar
from requests.structures import CaseInsensitiveDict
from requests.utils import (
    add_dict_to_cookiejar,
    default_headers,
    default_user_agent,
    get_encoding_from_headers,
    get_encodings_from_content,
    guess_json_utf,
    parse_dict_header,
    parse_header_links,
    unquote_header_value,
)

DEPRECATION = (
    "In requests 3.0, get_encodings_from_content will be removed. For "
    "more information, please see the discussion on issue #2266. (This"
    " warning should only appear once.)"
)


@pytest.mark.parametrize(
    "value, expected",
    (
        ("", {}),
        ("key_without_value", {"key_without_value": None}),
        ('foo="is a fish", bar="as well"', {"foo": "is a fish", "bar": "as well"}),
        ("a=b=c", {"a": "b=c"}),
        ('d="e, f", g', {"d": "e, f", "g": None}),
        ('h=""', {"h": ""}),
        ("h=", {"h": ""}),
        ("token=bare", {"token": "bare"}),
        (r'x="a\"b\\c"', {"x": 'a"b\\c'}),
        ("a=1, a=2", {"a": "2"}),
        ('realm="me@x.org", qop=auth', {"realm": "me@x.org", "qop": "auth"}),
    ),
)
def test_parse_dict_header(value, expected):
    assert parse_dict_header(value) == expected


@pytest.mark.parametrize(
    "value, is_filename, expected",
    (
        ("", False, ""),
        ("plain", False, "plain"),
        ('"quoted"', False, "quoted"),
        ('""', False, ""),
        ('"', False, ""),
        ('"open', False, '"open'),
        ('close"', False, 'close"'),
        (r'"a\"b"', False, 'a"b'),
        (r'"a\\b"', False, "a\\b"),
        (r'"C:\\dir\\f.txt"', True, "C:\\dir\\f.txt"),
        (r'"\\\\srv\\f.txt"', False, "\\\\srv\\f.txt"),
        # A quoted file name that starts like a UNC path only loses its quotes.
        (r'"\\\\srv\\f.txt"', True, "\\\\\\\\srv\\\\f.txt"),
        (r'"\\srv\share"', True, "\\\\srv\\share"),
    ),
)
def test_unquote_header_value(value, is_filename, expected):
    assert unquote_header_value(value, is_filename=is_filename) == expected


def test_unquote_header_value_is_no_filename_by_default():
    assert unquote_header_value(r'"\\srv\share"') == "\\srv\\share"
    assert unquote_header_value(r'"\\srv\share"', True) == "\\\\srv\\share"


@pytest.mark.parametrize(
    "value, expected",
    (
        ("", []),
        ("   ", []),
        ("<http://a/1>", [{"url": "http://a/1"}]),
        (
            '<http://a/1>; rel="next"; type=t, <http://a/2>',
            [{"url": "http://a/1", "rel": "next", "type": "t"}, {"url": "http://a/2"}],
        ),
        (
            "<http://a/1>; rel=front,<http://a/2>; rel='back'",
            [
                {"url": "http://a/1", "rel": "front"},
                {"url": "http://a/2", "rel": "back"},
            ],
        ),
        # Parameters end at the first one that is not one key and one value.
        (
            "<http://a/1>; rel=next; title=x=y; type=t",
            [{"url": "http://a/1", "rel": "next"}],
        ),
        ("<u>; rel=a;;type=b", [{"url": "u", "rel": "a"}]),
        ('http://a; REL = "Up" ', [{"url": "http://a", "REL": "Up"}]),
        ("<http://a/1>;", [{"url": "http://a/1"}]),
    ),
)
def test_parse_header_links(value, expected):
    assert parse_header_links(value) == expected


@pytest.mark.parametrize(
    "headers, expected",
    (
        ({}, None),
        ({"content-type": ""}, None),
        ({"Content-Type": "text/html"}, "ISO-8859-1"),
        ({"content-type": "text/plain"}, "ISO-8859-1"),
        ({"content-type": "application/json"}, "utf-8"),
        ({"CONTENT-TYPE": "application/json; indent=2"}, "utf-8"),
        ({"content-type": "image/png"}, None),
        ({"content-type": "text/plain; charset=utf-16"}, "utf-16"),
        ({"content-type": "text/plain; charset='utf-8'"}, "utf-8"),
        ({"content-type": 'application/json; CHARSET="latin1" ; x=y'}, "latin1"),
        ({"content-type": "image/png;charset=KOI8-R"}, "KOI8-R"),
        ({"content-type": "text/html; charset"}, "ISO-8859-1"),
        ({"content-length": "12"}, None),
    ),
)
def test_get_encoding_from_headers(headers, expected):
    assert get_encoding_from_headers(CaseInsensitiveDict(headers)) == expected


def test_get_encodings_from_content_orders_charset_pragma_and_xml():
    content = (
        '<?xml version="1.0" encoding="XML"?>'
        '<meta charset="HTML5">'
        '<meta http-equiv="Content-type" content="text/html;charset=HTML4" />'
    )
    with pytest.warns(DeprecationWarning) as record:
        assert get_encodings_from_content(content) == ["HTML5", "HTML4", "XML"]
    assert [str(warning.message) for warning in record] == [DEPRECATION]


@pytest.mark.parametrize(
    "content, expected",
    (
        ("", []),
        ("no declaration at all", []),
        ("<meta charset=utf-8>", ["utf-8"]),
        ("<META CHARSET='Shift_JIS'>", ["Shift_JIS"]),
        ('<?xml version="1.0" encoding="UTF-16"?>', ["UTF-16"]),
        # The XML declaration counts only at the very start.
        (' <?xml version="1.0" encoding="UTF-16"?>', []),
        ('<meta charset="a"><meta charset="b">', ["a", "b"]),
    ),
)
def test_get_encodings_from_content(content, expected):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        assert get_encodings_from_content(content) == expected


def test_get_encodings_from_content_warns_on_every_call():
    with warnings.catch_warnings(record=True) as record:
        warnings.simplefilter("always")
        get_encodings_from_content("")
        get_encodings_from_content("<meta charset=x>")
    messages = [
        str(warning.message)
        for warning in record
        if issubclass(warning.category, DeprecationWarning)
    ]
    assert messages == [DEPRECATION, DEPRECATION]


@pytest.mark.parametrize(
    "data, expected",
    (
        (b"", "utf-8"),
        (b"{", "utf-8"),
        (b"{}", "utf-8"),
        (b'{"a": 1}', "utf-8"),
        (b"\x00\x00\x00{", "utf-32-be"),
        (b"{\x00\x00\x00", "utf-32-le"),
        (b"\x00{\x00}", "utf-16-be"),
        (b"{\x00}\x00", "utf-16-le"),
        (b"\xef\xbb\xbf{}", "utf-8-sig"),
        (b"\xff\xfe{\x00", "utf-16"),
        (b"\xfe\xff\x00{", "utf-16"),
        (b"\xff\xfe\x00\x00", "utf-32"),
        (b"\x00\x00\xfe\xff", "utf-32"),
        (b"\x00{", None),
        (b"{\x00", None),
        (b"\x00\x00{\x00", None),
        (b"{\x00\x00}", None),
        (b"\x00{\x00\x00", None),
        (b"\x00\x00\x00\x00", None),
    ),
)
def test_guess_json_utf(data, expected):
    assert guess_json_utf(data) == expected


@pytest.mark.parametrize(
    "encoding, expected",
    (
        ("utf-8", "utf-8"),
        ("utf-16-be", "utf-16-be"),
        ("utf-16-le", "utf-16-le"),
        ("utf-32-be", "utf-32-be"),
        ("utf-32-le", "utf-32-le"),
        ("utf-8-sig", "utf-8-sig"),
        ("utf-16", "utf-16"),
        ("utf-32", "utf-32"),
    ),
)
def test_guess_json_utf_looks_at_the_first_four_bytes_only(encoding, expected):
    data = '{"key": "value \u20ac"}'.encode(encoding)
    assert guess_json_utf(data) == expected
    assert guess_json_utf(data + b"\x00\x00\x00\x00") == expected


def test_default_user_agent():
    assert default_user_agent() == "python-requests/" + requests.__version__
    assert default_user_agent("my-app") == "my-app/" + requests.__version__
    assert default_user_agent(name="") == "/" + requests.__version__


def test_default_headers():
    headers = default_headers()
    assert sorted(headers) == ["Accept", "Accept-Encoding", "Connection", "User-Agent"]
    assert len(headers) == 4
    assert headers["User-Agent"] == "python-requests/" + requests.__version__
    assert headers["Accept"] == "*/*"
    assert headers["Connection"] == "keep-alive"
    # The codings are joined with a comma and one space; which ones follow
    # gzip and deflate depends on the decoders that are installed.
    codings = headers["Accept-Encoding"].split(", ")
    assert codings[:2] == ["gzip", "deflate"]
    assert all(coding and coding == coding.strip(" ,") for coding in codings)
    assert all("," not in coding and " " not in coding for coding in codings)
    # Header names are found whatever their case.
    assert headers["user-agent"] == headers["User-Agent"]
    assert headers.get("ACCEPT") == "*/*"
    assert isinstance(headers, CaseInsensitiveDict)


def test_default_headers_gives_a_fresh_mapping_each_time():
    first = default_headers()
    first["Accept"] = "text/plain"
    del first["Connection"]
    second = default_headers()
    assert second["Accept"] == "*/*"
    assert second["Connection"] == "keep-alive"
    assert first["Accept"] == "text/plain"


@pytest.mark.parametrize("kind", ("requests", "standard"))
def test_add_dict_to_cookiejar(kind):
    jar = RequestsCookieJar() if kind == "requests" else cookielib.CookieJar()
    returned = add_dict_to_cookiejar(jar, {"some_cookie": "some_value", "b": "2"})
    assert {cookie.name: cookie.value for cookie in returned} == {
        "some_cookie": "some_value",
        "b": "2",
    }
    assert {cookie.name: cookie.value for cookie in jar} == {
        "some_cookie": "some_value",
        "b": "2",
    }
    assert len(jar) == 2


def test_add_dict_to_cookiejar_keeps_and_replaces_cookies():
    jar = RequestsCookieJar()
    jar.set("kept", "old")
    jar.set("replaced", "old")
    add_dict_to_cookiejar(jar, {})
    assert jar.get_dict() == {"kept": "old", "replaced": "old"}
    add_dict_to_cookiejar(jar, {"replaced": "new", "added": "1"})
    assert jar.get_dict() == {"kept": "old", "replaced": "new", "added": "1"}
    # The same cookies added again change nothing.
    add_dict_to_cookiejar(jar, {"replaced": "new", "added": "1"})
    assert jar.get_dict() == {"kept": "old", "replaced": "new", "added": "1"}
    assert len(jar) == 3
