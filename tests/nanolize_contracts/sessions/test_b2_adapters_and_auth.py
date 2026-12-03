"""Session adapter lookup, credential stripping, environment proxies and close().

Stands for tests of tests/test_requests.py that need no server.
"""

import pytest

import requests
from requests.adapters import HTTPAdapter
from requests.compat import urlparse
from requests.models import PreparedRequest


def test_session_get_adapter_prefix_matching():
    prefix = "https://example.com"
    more_specific_prefix = prefix + "/some/path"

    url_matching_only_prefix = prefix + "/another/path"
    url_matching_more_specific_prefix = more_specific_prefix + "/longer/path"
    url_not_matching_prefix = "https://another.example.com/"

    s = requests.Session()
    prefix_adapter = HTTPAdapter()
    more_specific_prefix_adapter = HTTPAdapter()
    s.mount(prefix, prefix_adapter)
    s.mount(more_specific_prefix, more_specific_prefix_adapter)

    assert s.get_adapter(url_matching_only_prefix) is prefix_adapter
    assert (
        s.get_adapter(url_matching_more_specific_prefix)
        is more_specific_prefix_adapter
    )
    assert s.get_adapter(url_not_matching_prefix) not in (
        prefix_adapter,
        more_specific_prefix_adapter,
    )


def test_session_get_adapter_prefix_matching_mixed_case():
    mixed_case_prefix = "hTtPs://eXamPle.CoM/MixEd_CAse_PREfix"
    url_matching_prefix = mixed_case_prefix + "/full_url"

    s = requests.Session()
    my_adapter = HTTPAdapter()
    s.mount(mixed_case_prefix, my_adapter)

    assert s.get_adapter(url_matching_prefix) is my_adapter


def test_session_get_adapter_prefix_matching_is_case_insensitive():
    mixed_case_prefix = "hTtPs://eXamPle.CoM/MixEd_CAse_PREfix"
    url_matching_prefix_with_different_case = (
        "HtTpS://exaMPLe.cOm/MiXeD_caSE_preFIX/another_url"
    )

    s = requests.Session()
    my_adapter = HTTPAdapter()
    s.mount(mixed_case_prefix, my_adapter)

    assert s.get_adapter(url_matching_prefix_with_different_case) is my_adapter


def test_session_get_adapter_prefix_with_trailing_slash():
    # from issue #6935
    prefix = "https://example.com/"  # trailing slash
    url_matching_prefix = "https://example.com/some/path"
    url_not_matching_prefix = "https://example.com.other.com/some/path"

    s = requests.Session()
    adapter = HTTPAdapter()
    s.mount(prefix, adapter)

    assert s.get_adapter(url_matching_prefix) is adapter
    assert s.get_adapter(url_not_matching_prefix) is not adapter


def test_session_get_adapter_prefix_without_trailing_slash():
    # from issue #6935
    prefix = "https://example.com"  # no trailing slash
    url_matching_prefix = "https://example.com/some/path"
    url_extended_hostname = "https://example.com.other.com/some/path"

    s = requests.Session()
    adapter = HTTPAdapter()
    s.mount(prefix, adapter)

    assert s.get_adapter(url_matching_prefix) is adapter
    assert s.get_adapter(url_extended_hostname) is adapter


def test_should_strip_auth_host_change():
    s = requests.Session()
    assert s.should_strip_auth("http://example.com/foo", "http://another.example.com/")


def test_should_strip_auth_http_downgrade():
    s = requests.Session()
    assert s.should_strip_auth("https://example.com/foo", "http://example.com/bar")


def test_should_strip_auth_https_upgrade():
    s = requests.Session()
    assert not s.should_strip_auth("http://example.com/foo", "https://example.com/bar")
    assert not s.should_strip_auth(
        "http://example.com:80/foo", "https://example.com/bar"
    )
    assert not s.should_strip_auth(
        "http://example.com/foo", "https://example.com:443/bar"
    )
    # Non-standard ports should trigger stripping
    assert s.should_strip_auth("http://example.com:8080/foo", "https://example.com/bar")
    assert s.should_strip_auth("http://example.com/foo", "https://example.com:8443/bar")


def test_should_strip_auth_port_change():
    s = requests.Session()
    assert s.should_strip_auth(
        "http://example.com:1234/foo", "https://example.com:4321/bar"
    )


@pytest.mark.parametrize(
    "old_uri, new_uri",
    (
        ("https://example.com:443/foo", "https://example.com/bar"),
        ("http://example.com:80/foo", "http://example.com/bar"),
        ("https://example.com/foo", "https://example.com:443/bar"),
        ("http://example.com/foo", "http://example.com:80/bar"),
    ),
)
def test_should_strip_auth_default_port(old_uri, new_uri):
    s = requests.Session()
    assert not s.should_strip_auth(old_uri, new_uri)


@pytest.mark.parametrize(
    "var,url,proxy",
    [
        ("http_proxy", "http://example.com", "socks5://proxy.com:9876"),
        ("https_proxy", "https://example.com", "socks5://proxy.com:9876"),
        ("all_proxy", "http://example.com", "socks5://proxy.com:9876"),
        ("all_proxy", "https://example.com", "socks5://proxy.com:9876"),
    ],
)
def test_proxy_env_vars_override_default(var, url, proxy, monkeypatch):
    for name in ("http_proxy", "https_proxy", "no_proxy", "ftp_proxy", "all_proxy"):
        monkeypatch.delenv(name, raising=False)
        monkeypatch.delenv(name.upper(), raising=False)

    session = requests.Session()
    prep = PreparedRequest()
    prep.prepare(method="GET", url=url)

    scheme = urlparse(url).scheme
    monkeypatch.setenv(var, proxy)
    proxies = session.rebuild_proxies(prep, {})
    assert scheme in proxies
    assert proxies[scheme] == proxy


def test_session_close_proxy_clear():
    # The original puts two mocks among the adapter's proxy managers and asserts
    # that close() clears each of them once. Here the two proxy managers are made
    # the public way, each is given a pool, and close() must leave both empty.
    session = requests.Session()
    adapter = session.get_adapter("http://example.com/")
    one = adapter.proxy_manager_for("http://one.proxy.invalid:3128")
    two = adapter.proxy_manager_for("http://two.proxy.invalid:3128")
    one.connection_from_url("http://example.com/")
    two.connection_from_url("http://example.org/")
    assert len(one.pools) == 1
    assert len(two.pools) == 1

    session.close()

    assert len(one.pools) == 0
    assert len(two.pools) == 0
