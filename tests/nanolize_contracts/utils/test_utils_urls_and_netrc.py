import netrc
import os

import pytest

from requests import sessions, utils
from requests.exceptions import InvalidURL
from requests.utils import (
    get_auth_from_url,
    get_netrc_auth,
    prepend_scheme_if_needed,
    requote_uri,
    unquote_unreserved,
    urldefragauth,
)

LOOKUPS = (utils.get_netrc_auth, sessions.get_netrc_auth)


@pytest.fixture
def home(tmp_path, monkeypatch):
    """An empty home directory, and no NETRC in the environment."""
    directory = tmp_path / "home"
    directory.mkdir()
    monkeypatch.delenv("NETRC", raising=False)
    monkeypatch.setenv("HOME", str(directory))
    monkeypatch.setenv("USERPROFILE", str(directory))
    return directory


def write_netrc(path, text):
    path.write_text(text, encoding="utf-8", newline="\n")
    return str(path)


@pytest.mark.parametrize(
    "uri, expected",
    (
        ("", ""),
        ("http://example.com/path", "http://example.com/path"),
        # Escapes of unreserved characters are resolved, in either case.
        ("%41%5a%61%7A%30%39%2D%2e%5F%7e", "AZaz09-._~"),
        ("a%20b%7Ec", "a%20b~c"),
        # Escapes of reserved and other characters stay as they are written.
        ("%2f%2F%3a%40%25", "%2f%2F%3a%40%25"),
        ("%e9%C3%A9%00", "%e9%C3%A9%00"),
        # A percent sign that starts no two-character escape stays.
        ("%", "%"),
        ("%4", "%4"),
        ("x%41%", "xA%"),
        ("100%!", "100%!"),
        ("%-1", "%-1"),
    ),
)
def test_unquote_unreserved(uri, expected):
    assert unquote_unreserved(uri) == expected


@pytest.mark.parametrize(
    "uri, sequence",
    (
        ("%zz", "zz"),
        ("http://example.com/%g1?x=%41", "g1"),
        ("%41%4x", "4x"),
    ),
)
def test_unquote_unreserved_refuses_an_escape_that_is_no_hex(uri, sequence):
    with pytest.raises(InvalidURL) as excinfo:
        unquote_unreserved(uri)
    assert str(excinfo.value) == f"Invalid percent-escape sequence: '{sequence}'"


@pytest.mark.parametrize(
    "uri, expected",
    (
        ("", ""),
        ("http://example.com/path?q=1#frag", "http://example.com/path?q=1#frag"),
        ("http://example.com/b c", "http://example.com/b%20c"),
        ("http://example.com/?q=\xe9", "http://example.com/?q=%C3%A9"),
        ("http://example.com/?x=%41%2f", "http://example.com/?x=A%2f"),
        ("http://example.com/~u/%7Euser", "http://example.com/~u/~user"),
        ("http://example.com/%25%20", "http://example.com/%25%20"),
        ("http://a.org/a[1]!$&'()*+,;=:@", "http://a.org/a[1]!$&'()*+,;=:@"),
        ('http://a.org/"<>^`{|}', "http://a.org/%22%3C%3E%5E%60%7B%7C%7D"),
        # A percent sign that starts no escape is left alone ...
        ("http://example.com/100%", "http://example.com/100%"),
        # ... but where an escape is no hex, every percent sign is quoted.
        ("http://example.com/%zz", "http://example.com/%25zz"),
        ("a b%zzc%41", "a%20b%25zzc%2541"),
    ),
)
def test_requote_uri(uri, expected):
    assert requote_uri(uri) == expected


def test_requote_uri_of_its_own_result_changes_nothing():
    once = requote_uri("http://example.com/a b?q=\xe9&x=%7e")
    assert once == "http://example.com/a%20b?q=%C3%A9&x=~"
    assert requote_uri(once) == once


@pytest.mark.parametrize(
    "url, scheme, expected",
    (
        ("example.com", "http", "http://example.com"),
        ("example.com/path", "http", "http://example.com/path"),
        ("example.com:8080/p?q=1#f", "https", "https://example.com:8080/p?q=1#f"),
        ("//example.com/path", "http", "http://example.com/path"),
        ("//user:pass@example.com/p", "http", "http://user:pass@example.com/p"),
        ("http://example.com", "https", "http://example.com"),
        ("https://u:p@example.com:8/p?q#f", "http", "https://u:p@example.com:8/p?q#f"),
        ("socks5://example.com:1080", "http", "socks5://example.com:1080"),
        ("", "http", "http://"),
    ),
)
def test_prepend_scheme_if_needed(url, scheme, expected):
    assert prepend_scheme_if_needed(url, scheme) == expected


@pytest.mark.parametrize(
    "url, expected",
    (
        ("http://user:pass@example.com/", ("user", "pass")),
        ("http://u%40x:p%3Aw@example.com/", ("u@x", "p:w")),
        ("http://%25:%20@example.com", ("%", " ")),
        ("http://a:b:c@example.com", ("a", "b:c")),
        ("http://user:@example.com", ("user", "")),
        ("http://:pass@example.com", ("", "pass")),
        # Without both a user and a password there is no auth at all.
        ("http://user@example.com/", ("", "")),
        ("http://example.com/", ("", "")),
        ("example.com", ("", "")),
        ("", ("", "")),
    ),
)
def test_get_auth_from_url(url, expected):
    assert get_auth_from_url(url) == expected


@pytest.mark.parametrize(
    "url, expected",
    (
        ("http://user:pass@example.com:8/p;x?q#frag", "http://example.com:8/p;x?q"),
        ("http://example.com/path", "http://example.com/path"),
        ("http://example.com", "http://example.com"),
        ("http://example.com/path#a#b", "http://example.com/path"),
        ("http://u@x@example.com/p#f", "http://example.com/p"),
        ("//user@example.com/p?q", "//example.com/p?q"),
        ("example.com/path#frag", "//example.com/path"),
        ("", ""),
    ),
)
def test_urldefragauth(url, expected):
    assert urldefragauth(url) == expected


@pytest.mark.parametrize("lookup", LOOKUPS, ids=("utils", "sessions"))
def test_get_netrc_auth_reads_the_file_that_netrc_names(lookup, home, monkeypatch):
    path = write_netrc(
        home / "credentials",
        "machine example.com login aaaa password bbbb\n"
        "machine other.example.com login cccc password dddd\n",
    )
    monkeypatch.setenv("NETRC", path)
    assert lookup("http://example.com/thing") == ("aaaa", "bbbb")
    assert lookup("https://user:pw@example.com:8443/thing?q=1") == ("aaaa", "bbbb")
    assert lookup(b"http://example.com/thing") == ("aaaa", "bbbb")
    assert lookup("http://other.example.com/") == ("cccc", "dddd")
    assert lookup("http://OTHER.example.com/") == ("cccc", "dddd")
    # A host the file does not name, and a URL without a host.
    assert lookup("http://unknown.example.com/") is None
    assert lookup("example.com") is None
    assert lookup("") is None
    assert lookup("http://example.com/thing", raise_errors=True) == ("aaaa", "bbbb")


def test_get_netrc_auth_uses_the_default_entry_for_other_hosts(home, monkeypatch):
    path = write_netrc(
        home / "credentials",
        "machine example.com login aaaa password bbbb\n"
        "default login anyone password anything\n",
    )
    monkeypatch.setenv("NETRC", path)
    assert get_netrc_auth("http://example.com/") == ("aaaa", "bbbb")
    assert get_netrc_auth("http://elsewhere.example.org/") == ("anyone", "anything")


def test_get_netrc_auth_takes_the_account_without_a_login(home, monkeypatch):
    path = write_netrc(
        home / "credentials",
        "machine example.com account acct password pw\n"
        "machine both.example.com login user account acct password pw\n"
        "machine nopass.example.com login user\n",
    )
    monkeypatch.setenv("NETRC", path)
    assert get_netrc_auth("http://example.com/") == ("acct", "pw")
    assert get_netrc_auth("http://both.example.com/") == ("user", "pw")
    assert get_netrc_auth("http://nopass.example.com/") == ("user", "")


def test_get_netrc_auth_without_any_file(home):
    assert get_netrc_auth("http://example.com/") is None
    assert get_netrc_auth("http://example.com/", raise_errors=True) is None


def test_get_netrc_auth_looks_in_the_home_directory(home):
    write_netrc(home / "_netrc", "machine example.com login under password score\n")
    assert get_netrc_auth("http://example.com/") == ("under", "score")
    # .netrc is looked for first.
    write_netrc(home / ".netrc", "machine example.com login dot password file\n")
    assert get_netrc_auth("http://example.com/") == ("dot", "file")
    os.remove(home / ".netrc")
    assert get_netrc_auth("http://example.com/") == ("under", "score")
    os.remove(home / "_netrc")
    assert get_netrc_auth("http://example.com/") is None


def test_get_netrc_auth_with_netrc_set_does_not_look_at_home(home, monkeypatch):
    write_netrc(home / ".netrc", "machine example.com login dot password file\n")
    monkeypatch.setenv("NETRC", str(home / "missing"))
    assert get_netrc_auth("http://example.com/") is None
    monkeypatch.setenv(
        "NETRC",
        write_netrc(home / "named", "machine example.com login named password one\n"),
    )
    assert get_netrc_auth("http://example.com/") == ("named", "one")
    monkeypatch.delenv("NETRC")
    assert get_netrc_auth("http://example.com/") == ("dot", "file")


@pytest.mark.parametrize("lookup", LOOKUPS, ids=("utils", "sessions"))
def test_get_netrc_auth_raises_a_parse_error_when_asked(lookup, home, monkeypatch):
    path = write_netrc(home / "credentials", "this is no netrc file\n")
    monkeypatch.setenv("NETRC", path)
    assert lookup("http://example.com/") is None
    assert lookup("http://example.com/", raise_errors=False) is None
    with pytest.raises(netrc.NetrcParseError):
        lookup("http://example.com/", raise_errors=True)
    # A URL without a host is answered before the file is read.
    assert lookup("example.com", raise_errors=True) is None


def test_get_netrc_auth_raises_a_read_error_only_when_asked(home, monkeypatch):
    unreadable = home / "a_directory"
    unreadable.mkdir()
    monkeypatch.setenv("NETRC", str(unreadable))
    assert get_netrc_auth("http://example.com/") is None
    with pytest.raises(OSError):
        get_netrc_auth("http://example.com/", raise_errors=True)
