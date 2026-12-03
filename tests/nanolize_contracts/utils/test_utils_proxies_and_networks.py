import os

import pytest

from requests.utils import (
    address_in_network,
    dotted_netmask,
    get_environ_proxies,
    is_ipv4_address,
    is_valid_cidr,
    select_proxy,
    set_environ,
    should_bypass_proxies,
)

PROXY_VARS = ("http_proxy", "https_proxy", "no_proxy", "ftp_proxy", "all_proxy")


@pytest.fixture
def no_proxy_env(monkeypatch):
    """An environment without any of the usual proxy variables."""
    for var in PROXY_VARS:
        monkeypatch.delenv(var, raising=False)
        monkeypatch.delenv(var.upper(), raising=False)
    return monkeypatch


@pytest.mark.parametrize(
    "mask, expected",
    (
        (0, "0.0.0.0"),
        (1, "128.0.0.0"),
        (8, "255.0.0.0"),
        (20, "255.255.240.0"),
        (24, "255.255.255.0"),
        (25, "255.255.255.128"),
        (31, "255.255.255.254"),
        (32, "255.255.255.255"),
    ),
)
def test_dotted_netmask(mask, expected):
    assert dotted_netmask(mask) == expected


@pytest.mark.parametrize(
    "ip, net, expected",
    (
        ("192.168.1.1", "192.168.1.0/24", True),
        ("192.168.1.1", "192.168.100.0/24", False),
        ("10.0.0.128", "10.0.0.128/25", True),
        ("10.0.0.255", "10.0.0.128/25", True),
        ("10.0.0.127", "10.0.0.128/25", False),
        ("1.2.3.4", "1.2.3.4/32", True),
        ("1.2.3.5", "1.2.3.4/32", False),
        ("127.255.255.255", "1.2.3.4/1", True),
        ("128.0.0.0", "1.2.3.4/1", False),
        # The host bits of the network do not count.
        ("192.168.1.77", "192.168.1.200/24", True),
    ),
)
def test_address_in_network(ip, net, expected):
    assert address_in_network(ip, net) is expected


@pytest.mark.parametrize(
    "value, expected",
    (
        ("8.8.8.8", True),
        ("0.0.0.0", True),
        ("255.255.255.255", True),
        ("8.8.8.8.8", False),
        ("256.1.1.1", False),
        ("localhost", False),
        ("example.com", False),
        ("", False),
    ),
)
def test_is_ipv4_address(value, expected):
    assert is_ipv4_address(value) is expected


@pytest.mark.parametrize(
    "value, expected",
    (
        ("192.168.1.0/24", True),
        ("1.2.3.4/1", True),
        ("1.2.3.4/32", True),
        ("1.2.3.4/0", False),
        ("1.2.3.4/33", False),
        ("1.2.3.4/-1", False),
        ("1.2.3.4", False),
        ("1.2.3.4/", False),
        ("1.2.3.4/a", False),
        ("1.2.3.4/8/8", False),
        ("example.com/8", False),
        ("8.8.8.8.8/8", False),
        ("/8", False),
        ("", False),
    ),
)
def test_is_valid_cidr(value, expected):
    assert is_valid_cidr(value) is expected


def test_set_environ_sets_and_restores_a_variable(monkeypatch):
    monkeypatch.setenv("UTILS_LEAF_VAR", "before")
    with set_environ("UTILS_LEAF_VAR", "during") as entered:
        assert entered is None
        assert os.environ["UTILS_LEAF_VAR"] == "during"
        with set_environ("UTILS_LEAF_VAR", "nested"):
            assert os.environ["UTILS_LEAF_VAR"] == "nested"
        assert os.environ["UTILS_LEAF_VAR"] == "during"
    assert os.environ["UTILS_LEAF_VAR"] == "before"


def test_set_environ_removes_a_variable_that_was_not_set(monkeypatch):
    monkeypatch.delenv("UTILS_LEAF_VAR", raising=False)
    with set_environ("UTILS_LEAF_VAR", "during"):
        assert os.environ["UTILS_LEAF_VAR"] == "during"
    assert "UTILS_LEAF_VAR" not in os.environ
    with set_environ("UTILS_LEAF_VAR", ""):
        assert os.environ["UTILS_LEAF_VAR"] == ""
    assert "UTILS_LEAF_VAR" not in os.environ


def test_set_environ_with_none_changes_nothing(monkeypatch):
    monkeypatch.delenv("UTILS_LEAF_VAR", raising=False)
    with set_environ("UTILS_LEAF_VAR", None):
        assert "UTILS_LEAF_VAR" not in os.environ
        monkeypatch.setenv("UTILS_LEAF_VAR", "set inside")
    # What the block did itself is not undone.
    assert os.environ["UTILS_LEAF_VAR"] == "set inside"
    with set_environ("UTILS_LEAF_VAR", None):
        assert os.environ["UTILS_LEAF_VAR"] == "set inside"
    assert os.environ["UTILS_LEAF_VAR"] == "set inside"


def test_set_environ_restores_after_an_error(monkeypatch):
    monkeypatch.setenv("UTILS_LEAF_VAR", "before")
    monkeypatch.delenv("UTILS_LEAF_OTHER", raising=False)
    with pytest.raises(KeyError):
        with set_environ("UTILS_LEAF_VAR", "during"):
            with set_environ("UTILS_LEAF_OTHER", "during"):
                assert os.environ["UTILS_LEAF_OTHER"] == "during"
                raise KeyError("inside the block")
    assert os.environ["UTILS_LEAF_VAR"] == "before"
    assert "UTILS_LEAF_OTHER" not in os.environ


@pytest.mark.parametrize(
    "url, no_proxy, expected",
    (
        ("http://example.com/", "example.com", True),
        ("http://example.com:8080/path", "example.com", True),
        ("http://user:pass@example.com/", "example.com", True),
        ("http://sub.example.com/", "example.com", True),
        ("http://sub.example.com/", ".example.com", True),
        ("http://example.com/", ".example.com", True),
        ("http://badexample.com/", "example.com", False),
        ("http://example.com.evil.org/", "example.com", False),
        ("http://example.org/", "example.com", False),
        # An entry with a port matches that port only.
        ("http://example.com:8080/", "example.com:8080", True),
        ("http://sub.example.com:8080/", "example.com:8080", True),
        ("http://example.com:9090/", "example.com:8080", False),
        ("http://example.com/", "example.com:8080", False),
        # Entries are separated by commas; spaces and empty entries are skipped.
        ("http://b.org/", "a.org, b.org", True),
        ("http://b.org/", " , a.org ,, b.org , ", True),
        ("http://c.org/", "a.org, b.org", False),
        ("http://c.org/", ",", False),
        # An address is matched by itself or by a network that holds it.
        ("http://192.168.0.5/", "192.168.0.5", True),
        ("http://192.168.0.5:8080/", "192.168.0.5", True),
        ("http://192.168.0.5/", "192.168.0.0/24", True),
        ("http://192.168.0.5/", "10.0.0.0/8, 192.168.0.0/16", True),
        ("http://192.168.1.5/", "192.168.0.0/24", False),
        ("http://192.168.0.5/", "192.168.0.6", False),
        ("http://192.168.0.5/", "192.168.0.0/0", False),
    ),
)
def test_should_bypass_proxies_with_a_no_proxy_argument(
    url, no_proxy, expected, no_proxy_env
):
    assert should_bypass_proxies(url, no_proxy=no_proxy) is expected
    # The argument counts, whatever the environment says.
    no_proxy_env.setenv("no_proxy", "example.com, b.org, c.org, 192.168.0.0/16")
    assert should_bypass_proxies(url, no_proxy=no_proxy) is expected
    assert os.environ["no_proxy"] == "example.com, b.org, c.org, 192.168.0.0/16"


@pytest.mark.parametrize(
    "url",
    ("file:///etc/motd", "/just/a/path", "", "mailto:someone@example.com"),
)
def test_should_bypass_proxies_for_a_url_without_a_host(url, no_proxy_env):
    assert should_bypass_proxies(url, no_proxy=None) is True
    assert should_bypass_proxies(url, no_proxy="example.com") is True


def test_should_bypass_proxies_reads_the_environment_without_an_argument(
    no_proxy_env,
):
    assert should_bypass_proxies("http://example.com/", no_proxy=None) is False
    no_proxy_env.setenv("NO_PROXY", "example.com")
    assert should_bypass_proxies("http://example.com/", no_proxy=None) is True
    assert should_bypass_proxies("http://sub.example.com:80/", no_proxy=None) is True
    assert should_bypass_proxies("http://other.org/", no_proxy=None) is False
    no_proxy_env.delenv("NO_PROXY")
    no_proxy_env.setenv("no_proxy", "192.168.0.0/24, other.org")
    assert should_bypass_proxies("http://192.168.0.9/", no_proxy=None) is True
    assert should_bypass_proxies("http://other.org/", no_proxy=None) is True
    assert should_bypass_proxies("http://example.com/", no_proxy=None) is False
    no_proxy_env.delenv("no_proxy")
    assert should_bypass_proxies("http://other.org/", no_proxy=None) is False


def test_should_bypass_proxies_leaves_the_environment_as_it_was(no_proxy_env):
    assert should_bypass_proxies("http://example.com/", no_proxy="example.com")
    assert not should_bypass_proxies("http://example.com/", no_proxy="other.org")
    assert "no_proxy" not in os.environ
    assert "NO_PROXY" not in os.environ
    no_proxy_env.setenv("no_proxy", "kept.org")
    assert not should_bypass_proxies("http://example.com/", no_proxy="other.org")
    assert os.environ["no_proxy"] == "kept.org"
    assert should_bypass_proxies("http://kept.org/", no_proxy=None) is True


def test_get_environ_proxies_gives_the_proxies_of_the_environment(no_proxy_env):
    no_proxy_env.setenv("http_proxy", "http://proxy.example.org:3128")
    no_proxy_env.setenv("https_proxy", "http://secure.example.org:3129")
    proxies = get_environ_proxies("http://example.com/")
    assert proxies["http"] == "http://proxy.example.org:3128"
    assert proxies["https"] == "http://secure.example.org:3129"
    assert "no" not in proxies
    assert get_environ_proxies("http://example.com/", None) == proxies
    assert get_environ_proxies("http://example.com/", no_proxy="other.org") == proxies


def test_get_environ_proxies_is_empty_for_a_url_that_bypasses(no_proxy_env):
    no_proxy_env.setenv("http_proxy", "http://proxy.example.org:3128")
    assert get_environ_proxies("http://example.com/", no_proxy="example.com") == {}
    assert get_environ_proxies("http://a.example.com:80/", "example.com") == {}
    assert get_environ_proxies("http://10.1.2.3/", no_proxy="10.0.0.0/8") == {}
    assert get_environ_proxies("file:///etc/motd") == {}
    no_proxy_env.setenv("no_proxy", "example.com")
    assert get_environ_proxies("http://example.com/") == {}
    other = get_environ_proxies("http://other.org/")
    assert other["http"] == "http://proxy.example.org:3128"
    assert other["no"] == "example.com"
    no_proxy_env.delenv("no_proxy")
    again = get_environ_proxies("http://example.com/")
    assert again["http"] == "http://proxy.example.org:3128"
    assert "no" not in again


@pytest.mark.parametrize(
    "url, proxies, expected",
    (
        ("http://example.com/", None, None),
        ("http://example.com/", {}, None),
        ("http://example.com/", {"https": "s"}, None),
        ("http://example.com/", {"http": "h", "all": "a"}, "h"),
        ("https://example.com/", {"http": "h", "all": "a"}, "a"),
        (
            "http://example.com/",
            {
                "http://example.com": "host",
                "http": "scheme",
                "all://example.com": "all-host",
                "all": "all",
            },
            "host",
        ),
        (
            "http://example.com/",
            {"http": "scheme", "all://example.com": "all-host", "all": "all"},
            "scheme",
        ),
        (
            "http://example.com/",
            {"all://example.com": "all-host", "all": "all"},
            "all-host",
        ),
        ("http://example.com/", {"all://other.org": "x", "all": "all"}, "all"),
        ("http://example.com/", {"http://other.org": "x"}, None),
        # The host is compared without its port and in lower case.
        ("HTTP://EXAMPLE.com:8080/", {"http://example.com": "host"}, "host"),
        ("http://example.com:8080/", {"http://example.com:8080": "x"}, None),
        # A key that is found decides, also with no proxy as its value.
        ("http://example.com/", {"http": None, "all": "a"}, None),
        # A URL without a host has its scheme and "all" to go by.
        ("file:///etc/motd", {"file": "f", "all": "a"}, "f"),
        ("file:///etc/motd", {"all": "a"}, "a"),
        ("file:///etc/motd", {"http": "h"}, None),
        ("file:///etc/motd", None, None),
    ),
)
def test_select_proxy(url, proxies, expected):
    assert select_proxy(url, proxies) == expected
