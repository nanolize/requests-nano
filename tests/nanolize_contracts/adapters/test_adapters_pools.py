"""Construction, pickling state, pool managers and connection pools of HTTPAdapter."""

import pickle
import warnings

import pytest
from urllib3.connectionpool import HTTPConnectionPool, HTTPSConnectionPool
from urllib3.poolmanager import PoolManager, ProxyManager
from urllib3.util.retry import Retry

import requests
from requests.adapters import HTTPAdapter
from requests.exceptions import InvalidProxyURL, InvalidURL

DEPRECATION = (
    "`get_connection` has been deprecated in favor of "
    "`get_connection_with_tls_context`. Custom HTTPAdapter subclasses "
    "will need to migrate for Requests>=2.32.2. Please see "
    "https://github.com/psf/requests/pull/6710 for more details."
)
MALFORMED_PROXY = (
    "Please check proxy URL. It is malformed and could be missing the host."
)


def prepared(url):
    return requests.Request("GET", url).prepare()


def state_without_retries(adapter):
    state = dict(adapter.__getstate__())
    state.pop("max_retries")
    return state


def test_default_adapter_state():
    adapter = HTTPAdapter()
    state = adapter.__getstate__()
    assert sorted(state) == [
        "_pool_block",
        "_pool_connections",
        "_pool_maxsize",
        "config",
        "max_retries",
    ]
    assert state["_pool_connections"] == 10
    assert state["_pool_maxsize"] == 10
    assert state["_pool_block"] is False
    assert state["config"] == {}
    assert isinstance(state["max_retries"], Retry)
    assert state["max_retries"].total == 0
    assert state["max_retries"].read is False
    assert adapter.config == {}
    assert adapter.proxy_manager == {}
    assert isinstance(adapter.poolmanager, PoolManager)
    assert adapter.poolmanager.connection_pool_kw == {"maxsize": 10, "block": False}


def test_constructor_arguments_are_kept_in_the_state():
    adapter = HTTPAdapter(
        pool_connections=2,
        pool_maxsize=3,
        max_retries=4,
        pool_block=True,
    )
    assert state_without_retries(adapter) == {
        "config": {},
        "_pool_connections": 2,
        "_pool_maxsize": 3,
        "_pool_block": True,
    }
    assert adapter.poolmanager.connection_pool_kw == {"maxsize": 3, "block": True}


def test_max_retries_zero_is_a_retry_that_never_retries_reads():
    retries = HTTPAdapter(max_retries=0).max_retries
    assert isinstance(retries, Retry)
    assert retries.total == 0
    assert retries.read is False


def test_max_retries_integer_becomes_a_retry_with_that_total():
    retries = HTTPAdapter(max_retries=1).max_retries
    assert isinstance(retries, Retry)
    assert retries.total == 1
    assert retries.read is None
    assert retries.connect is None
    assert HTTPAdapter(max_retries=5).max_retries.total == 5


def test_max_retries_retry_object_keeps_its_configuration():
    configured = Retry(total=7, connect=2, backoff_factor=0.5)
    retries = HTTPAdapter(max_retries=configured).max_retries
    assert isinstance(retries, Retry)
    assert retries.total == 7
    assert retries.connect == 2
    assert retries.backoff_factor == 0.5


def test_pickle_round_trip_restores_configuration_and_fresh_managers():
    adapter = HTTPAdapter(
        pool_connections=2,
        pool_maxsize=3,
        max_retries=4,
        pool_block=True,
    )
    adapter.proxy_manager_for("http://proxy.local:3128")
    adapter.get_connection_with_tls_context(prepared("http://example.com/"), True)
    assert len(adapter.proxy_manager) == 1

    restored = pickle.loads(pickle.dumps(adapter))

    assert isinstance(restored, HTTPAdapter)
    assert state_without_retries(restored) == {
        "config": {},
        "_pool_connections": 2,
        "_pool_maxsize": 3,
        "_pool_block": True,
    }
    assert restored.max_retries.total == 4
    assert restored.proxy_manager == {}
    assert restored.config == {}
    assert restored.poolmanager.connection_pool_kw == {"maxsize": 3, "block": True}
    assert len(restored.poolmanager.pools) == 0
    pool = restored.get_connection_with_tls_context(
        prepared("http://example.com/"), True
    )
    assert (pool.host, pool.port, pool.block) == ("example.com", 80, True)


def test_setstate_replaces_configuration_and_rebuilds_the_pool_manager():
    adapter = HTTPAdapter()
    adapter.proxy_manager_for("http://proxy.local:3128")
    adapter.get_connection_with_tls_context(prepared("http://example.com/"), True)

    adapter.__setstate__(
        {
            "max_retries": Retry(6),
            "config": {"key": "value"},
            "_pool_connections": 1,
            "_pool_maxsize": 4,
            "_pool_block": True,
        }
    )

    assert adapter.max_retries.total == 6
    assert adapter.config == {"key": "value"}
    assert adapter.proxy_manager == {}
    assert state_without_retries(adapter) == {
        "config": {"key": "value"},
        "_pool_connections": 1,
        "_pool_maxsize": 4,
        "_pool_block": True,
    }
    assert adapter.poolmanager.connection_pool_kw == {"maxsize": 4, "block": True}
    assert len(adapter.poolmanager.pools) == 0


def test_getstate_then_setstate_copies_one_adapter_onto_another():
    source = HTTPAdapter(pool_connections=3, pool_maxsize=5, max_retries=2)
    target = HTTPAdapter()
    target.__setstate__(source.__getstate__())
    assert state_without_retries(target) == state_without_retries(source)
    assert target.max_retries.total == 2
    assert target.poolmanager.connection_pool_kw == {"maxsize": 5, "block": False}


def test_init_poolmanager_replaces_the_manager_and_records_the_sizes():
    adapter = HTTPAdapter()
    adapter.get_connection_with_tls_context(prepared("http://example.com/"), True)
    assert len(adapter.poolmanager.pools) == 1

    assert adapter.init_poolmanager(2, 3, block=True, timeout=7.5) is None

    assert isinstance(adapter.poolmanager, PoolManager)
    assert len(adapter.poolmanager.pools) == 0
    assert adapter.poolmanager.connection_pool_kw == {
        "maxsize": 3,
        "block": True,
        "timeout": 7.5,
    }
    assert state_without_retries(adapter) == {
        "config": {},
        "_pool_connections": 2,
        "_pool_maxsize": 3,
        "_pool_block": True,
    }

    # block falls back to non-blocking when it is not given
    adapter.init_poolmanager(1, 1)
    assert adapter.poolmanager.connection_pool_kw == {"maxsize": 1, "block": False}
    assert state_without_retries(adapter) == {
        "config": {},
        "_pool_connections": 1,
        "_pool_maxsize": 1,
        "_pool_block": False,
    }


def test_pool_connections_bounds_the_number_of_cached_pools():
    adapter = HTTPAdapter(pool_connections=1)
    adapter.get_connection_with_tls_context(prepared("http://one.example/"), True)
    adapter.get_connection_with_tls_context(prepared("http://two.example/"), True)
    assert len(adapter.poolmanager.pools) == 1

    roomy = HTTPAdapter(pool_connections=2)
    roomy.get_connection_with_tls_context(prepared("http://one.example/"), True)
    roomy.get_connection_with_tls_context(prepared("http://two.example/"), True)
    assert len(roomy.poolmanager.pools) == 2


@pytest.mark.parametrize(
    "url, verify, cert, host_params, pool_kwargs",
    [
        (
            "https://example.com:8443/x",
            True,
            None,
            {"scheme": "https", "host": "example.com", "port": 8443},
            {"cert_reqs": "CERT_REQUIRED"},
        ),
        (
            "https://example.com/x",
            False,
            None,
            {"scheme": "https", "host": "example.com", "port": None},
            {"cert_reqs": "CERT_NONE"},
        ),
        (
            "HTTP://Example.COM/x",
            True,
            None,
            {"scheme": "http", "host": "example.com", "port": None},
            {"cert_reqs": "CERT_REQUIRED"},
        ),
        (
            "http://[::1]:8080/x",
            True,
            None,
            {"scheme": "http", "host": "::1", "port": 8080},
            {"cert_reqs": "CERT_REQUIRED"},
        ),
        (
            "https://example.com/x",
            True,
            "client.pem",
            {"scheme": "https", "host": "example.com", "port": None},
            {"cert_reqs": "CERT_REQUIRED", "cert_file": "client.pem"},
        ),
        (
            "https://example.com/x",
            False,
            ("client.pem", "client.key"),
            {"scheme": "https", "host": "example.com", "port": None},
            {
                "cert_reqs": "CERT_NONE",
                "cert_file": "client.pem",
                "key_file": "client.key",
            },
        ),
    ],
)
def test_pool_key_attributes(url, verify, cert, host_params, pool_kwargs):
    result = HTTPAdapter().build_connection_pool_key_attributes(
        prepared(url), verify, cert
    )
    assert result == (host_params, pool_kwargs)


def test_pool_key_attributes_cert_defaults_to_none():
    result = HTTPAdapter().build_connection_pool_key_attributes(
        prepared("https://example.com/x"), True
    )
    assert result == (
        {"scheme": "https", "host": "example.com", "port": None},
        {"cert_reqs": "CERT_REQUIRED"},
    )


def test_pool_key_attributes_for_a_ca_bundle_file_and_a_ca_directory(tmp_path):
    adapter = HTTPAdapter()
    request = prepared("https://example.com/x")
    bundle = tmp_path / "ca.pem"
    bundle.write_text("", encoding="utf-8")
    host = {"scheme": "https", "host": "example.com", "port": None}

    assert adapter.build_connection_pool_key_attributes(request, str(bundle)) == (
        host,
        {"ca_certs": str(bundle), "cert_reqs": "CERT_REQUIRED"},
    )
    assert adapter.build_connection_pool_key_attributes(request, str(tmp_path)) == (
        host,
        {"ca_cert_dir": str(tmp_path), "cert_reqs": "CERT_REQUIRED"},
    )
    # a path that does not exist is taken for a bundle file
    missing = str(tmp_path / "missing.pem")
    assert adapter.build_connection_pool_key_attributes(request, missing) == (
        host,
        {"ca_certs": missing, "cert_reqs": "CERT_REQUIRED"},
    )


def test_connection_with_tls_context_for_plain_http():
    adapter = HTTPAdapter(pool_maxsize=3, pool_block=True)
    pool = adapter.get_connection_with_tls_context(
        prepared("http://example.com/x"), True
    )
    assert isinstance(pool, HTTPConnectionPool)
    assert not isinstance(pool, HTTPSConnectionPool)
    assert (pool.scheme, pool.host, pool.port) == ("http", "example.com", 80)
    assert pool.block is True
    assert pool.proxy is None


def test_connection_with_tls_context_for_https_carries_the_tls_settings(tmp_path):
    adapter = HTTPAdapter()
    bundle = tmp_path / "ca.pem"
    bundle.write_text("", encoding="utf-8")
    pool = adapter.get_connection_with_tls_context(
        prepared("https://example.com:8443/x"),
        str(bundle),
        cert=("client.pem", "client.key"),
    )
    assert isinstance(pool, HTTPSConnectionPool)
    assert (pool.scheme, pool.host, pool.port) == ("https", "example.com", 8443)
    assert pool.cert_reqs == "CERT_REQUIRED"
    assert pool.ca_certs == str(bundle)
    assert pool.ca_cert_dir is None
    assert pool.cert_file == "client.pem"
    assert pool.key_file == "client.key"

    unverified = adapter.get_connection_with_tls_context(
        prepared("https://example.com:8443/x"), False
    )
    assert unverified.cert_reqs == "CERT_NONE"
    assert unverified.ca_certs is None
    assert unverified.cert_file is None

    directory = adapter.get_connection_with_tls_context(
        prepared("https://example.com:8443/x"), str(tmp_path)
    )
    assert directory.cert_reqs == "CERT_REQUIRED"
    assert directory.ca_cert_dir == str(tmp_path)
    assert directory.ca_certs is None


def test_connection_pools_are_shared_by_host_and_separated_by_tls_settings():
    adapter = HTTPAdapter()
    adapter.get_connection_with_tls_context(prepared("https://example.com/a"), True)
    assert len(adapter.poolmanager.pools) == 1
    # another path of the same host with the same settings: the same pool
    adapter.get_connection_with_tls_context(prepared("https://example.com/b"), True)
    assert len(adapter.poolmanager.pools) == 1
    # other TLS settings, another port or another host: a pool of their own
    adapter.get_connection_with_tls_context(prepared("https://example.com/a"), False)
    assert len(adapter.poolmanager.pools) == 2
    adapter.get_connection_with_tls_context(
        prepared("https://example.com/a"), True, cert="client.pem"
    )
    assert len(adapter.poolmanager.pools) == 3
    adapter.get_connection_with_tls_context(
        prepared("https://example.com:8443/a"), True
    )
    assert len(adapter.poolmanager.pools) == 4
    adapter.get_connection_with_tls_context(prepared("https://other.example/"), True)
    assert len(adapter.poolmanager.pools) == 5


def test_connection_with_tls_context_through_an_http_proxy():
    adapter = HTTPAdapter()
    proxies = {"http": "proxy.local:3128", "https": "http://secure.local:3129"}

    pool = adapter.get_connection_with_tls_context(
        prepared("http://example.com/x"), True, proxies=proxies
    )
    # plain HTTP is sent to the proxy itself
    assert isinstance(pool, HTTPConnectionPool)
    assert (pool.host, pool.port) == ("proxy.local", 3128)
    assert pool.proxy.host == "proxy.local"
    # the scheme is added to a proxy URL that has none
    assert sorted(adapter.proxy_manager) == ["http://proxy.local:3128"]
    assert len(adapter.poolmanager.pools) == 0

    tunnel = adapter.get_connection_with_tls_context(
        prepared("https://example.com/x"), False, proxies=proxies
    )
    # HTTPS is tunnelled: the pool is the target's, with the proxy attached
    assert isinstance(tunnel, HTTPSConnectionPool)
    assert (tunnel.host, tunnel.port) == ("example.com", 443)
    assert (tunnel.proxy.host, tunnel.proxy.port) == ("secure.local", 3129)
    assert tunnel.cert_reqs == "CERT_NONE"
    assert sorted(adapter.proxy_manager) == [
        "http://proxy.local:3128",
        "http://secure.local:3129",
    ]


def test_connection_with_tls_context_ignores_a_proxy_of_another_scheme():
    adapter = HTTPAdapter()
    pool = adapter.get_connection_with_tls_context(
        prepared("http://example.com/x"),
        True,
        proxies={"https": "http://proxy.local:3128"},
    )
    assert (pool.host, pool.port) == ("example.com", 80)
    assert pool.proxy is None
    assert adapter.proxy_manager == {}


@pytest.mark.parametrize("proxy", ["http://", "http://:3128", "http:///path"])
def test_connection_with_tls_context_rejects_a_proxy_without_host(proxy):
    adapter = HTTPAdapter()
    with pytest.raises(InvalidProxyURL) as excinfo:
        adapter.get_connection_with_tls_context(
            prepared("http://example.com/x"), True, proxies={"http": proxy}
        )
    assert str(excinfo.value) == MALFORMED_PROXY
    assert isinstance(excinfo.value, InvalidURL)
    assert adapter.proxy_manager == {}


def test_connection_with_tls_context_rejects_a_port_out_of_range():
    request = prepared("ws://example.com:99999999/x")
    with pytest.raises(InvalidURL) as excinfo:
        HTTPAdapter().get_connection_with_tls_context(request, True)
    assert excinfo.value.request.url == "ws://example.com:99999999/x"


def test_get_connection_is_deprecated_and_still_returns_a_pool():
    adapter = HTTPAdapter()
    with pytest.warns(DeprecationWarning) as record:
        pool = adapter.get_connection("HTTP://example.com:8080/x")
    assert [str(warning.message) for warning in record] == [DEPRECATION]
    assert isinstance(pool, HTTPConnectionPool)
    assert (pool.scheme, pool.host, pool.port) == ("http", "example.com", 8080)

    with pytest.warns(DeprecationWarning):
        secure = adapter.get_connection("https://example.com/x", None)
    assert isinstance(secure, HTTPSConnectionPool)
    assert (secure.host, secure.port) == ("example.com", 443)


def test_get_connection_warns_on_every_call():
    adapter = HTTPAdapter()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        adapter.get_connection("http://example.com/x")
        adapter.get_connection("http://example.com/x")
    messages = [
        str(warning.message)
        for warning in caught
        if issubclass(warning.category, DeprecationWarning)
    ]
    assert messages == [DEPRECATION, DEPRECATION]


def test_get_connection_through_a_proxy_and_with_a_malformed_proxy():
    adapter = HTTPAdapter()
    with pytest.warns(DeprecationWarning):
        pool = adapter.get_connection(
            "http://example.com/x", {"http": "proxy.local:3128"}
        )
    assert (pool.host, pool.port) == ("proxy.local", 3128)
    assert sorted(adapter.proxy_manager) == ["http://proxy.local:3128"]

    with pytest.warns(DeprecationWarning):
        with pytest.raises(InvalidProxyURL) as excinfo:
            adapter.get_connection("http://example.com/x", {"http": "http://"})
    assert str(excinfo.value) == MALFORMED_PROXY


def test_proxy_manager_for_an_http_proxy_with_credentials():
    adapter = HTTPAdapter(pool_connections=2, pool_maxsize=3, pool_block=True)
    proxy = "http://u:p@proxy.local:3128"
    manager = adapter.proxy_manager_for(proxy)
    assert isinstance(manager, ProxyManager)
    url = manager.proxy
    assert (url.scheme, url.host, url.port) == ("http", "proxy.local", 3128)
    assert dict(manager.proxy_headers) == {"Proxy-Authorization": "Basic dTpw"}
    assert manager.connection_pool_kw["maxsize"] == 3
    assert manager.connection_pool_kw["block"] is True
    assert sorted(adapter.proxy_manager) == [proxy]


def test_proxy_manager_for_passes_keyword_arguments_and_caches_by_proxy():
    adapter = HTTPAdapter()
    proxy = "http://proxy.local:3128"
    manager = adapter.proxy_manager_for(proxy, timeout=5)
    assert dict(manager.proxy_headers) == {}
    assert manager.connection_pool_kw["timeout"] == 5
    assert manager.connection_pool_kw["maxsize"] == 10
    assert manager.connection_pool_kw["block"] is False

    # the manager of a proxy is kept: later keyword arguments change nothing
    again = adapter.proxy_manager_for(proxy, timeout=9)
    assert again.connection_pool_kw["timeout"] == 5
    assert len(adapter.proxy_manager) == 1

    other = adapter.proxy_manager_for("http://other.local:3128", timeout=9)
    assert other.connection_pool_kw["timeout"] == 9
    assert sorted(adapter.proxy_manager) == [
        "http://other.local:3128",
        "http://proxy.local:3128",
    ]


def test_proxy_manager_for_a_socks_proxy():
    socks = pytest.importorskip("urllib3.contrib.socks")
    adapter = HTTPAdapter(pool_maxsize=4)
    proxy = "socks5://u:p@proxy.local:1080"
    manager = adapter.proxy_manager_for(proxy)
    assert isinstance(manager, socks.SOCKSProxyManager)
    assert manager.proxy_url == proxy
    assert manager.connection_pool_kw["maxsize"] == 4
    assert manager.connection_pool_kw["block"] is False
    assert sorted(adapter.proxy_manager) == [proxy]


def test_close_clears_the_pools_and_leaves_the_adapter_usable():
    adapter = HTTPAdapter()
    request = prepared("http://example.com/x")
    proxies = {"http": "http://proxy.local:3128"}
    adapter.get_connection_with_tls_context(request, True)
    adapter.get_connection_with_tls_context(request, True, proxies=proxies)
    manager = adapter.proxy_manager_for("http://proxy.local:3128")
    assert len(adapter.poolmanager.pools) == 1
    assert len(manager.pools) == 1

    assert adapter.close() is None
    assert len(adapter.poolmanager.pools) == 0
    assert len(manager.pools) == 0

    # closing again changes nothing, and new pools are made on demand
    assert adapter.close() is None
    assert len(adapter.poolmanager.pools) == 0
    pool = adapter.get_connection_with_tls_context(request, True)
    assert (pool.host, pool.port) == ("example.com", 80)
    assert len(adapter.poolmanager.pools) == 1
