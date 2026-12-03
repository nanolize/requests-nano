"""Inputs of HTTPAdapter whose results are recorded on the original."""

import pickle
import warnings

import requests
from requests.adapters import HTTPAdapter


def prepared(url, method="GET", **kwargs):
    return requests.Request(method, url, **kwargs).prepare()


def plain_state(adapter):
    state = dict(adapter.__getstate__())
    retries = state.pop("max_retries")
    state["retries_total"] = retries.total
    state["retries_read"] = retries.read
    return sorted(state.items())


def scenario_proxy_headers_non_ascii_credentials():
    return HTTPAdapter().proxy_headers("http://\xfcser:p\xe4ssword@proxy.local")


def scenario_proxy_headers_percent_encoded_credentials():
    return HTTPAdapter().proxy_headers("http://us%3Aer:p%2Fss%25@proxy.local:8080")


def scenario_proxy_headers_socks_url_with_credentials():
    return HTTPAdapter().proxy_headers("socks5://u:p@proxy.local:1080")


def scenario_proxy_headers_url_without_scheme():
    return HTTPAdapter().proxy_headers("user:pass@proxy.local:3128")


def scenario_proxy_headers_password_with_colon():
    return HTTPAdapter().proxy_headers("http://user:pa:ss@proxy.local")


def scenario_request_url_query_only_through_http_proxy():
    request = prepared("http://example.com?a=1&b=2")
    return HTTPAdapter().request_url(request, {"http": "http://proxy.local:3128"})


def scenario_request_url_path_with_spaces_and_unicode():
    request = prepared("http://example.com/a b/é?q=x y")
    return HTTPAdapter().request_url(request, None)


def scenario_request_url_host_specific_proxy_wins_over_scheme_proxy():
    request = prepared("http://example.com/x#frag")
    proxies = {
        "http": "socks5://proxy.local:1080",
        "http://example.com": "http://proxy.local:3128",
    }
    return HTTPAdapter().request_url(request, proxies)


def scenario_request_url_all_socks_proxy():
    request = prepared("http://example.com/x?y=1#frag")
    return HTTPAdapter().request_url(request, {"all": "socks4://proxy.local:1080"})


def scenario_request_url_non_http_scheme():
    return HTTPAdapter().request_url(prepared("ws://example.com:99/chat?x=1"), None)


def scenario_pool_key_attributes_verify_none():
    request = prepared("https://example.com/x")
    return HTTPAdapter().build_connection_pool_key_attributes(request, None)


def scenario_pool_key_attributes_url_with_credentials_and_upper_case():
    request = prepared("HTTPS://User:Pass@Example.COM:8443/Path")
    return HTTPAdapter().build_connection_pool_key_attributes(request, False)


def scenario_pool_key_attributes_non_http_scheme_without_host():
    return HTTPAdapter().build_connection_pool_key_attributes(prepared("foo:bar"), True)


def scenario_connection_with_tls_context_proxy_without_host():
    request = prepared("http://example.com/x")
    proxies = {"http": "http:///nohost"}
    return HTTPAdapter().get_connection_with_tls_context(request, True, proxies)


def scenario_connection_with_tls_context_all_proxy_for_https():
    adapter = HTTPAdapter()
    request = prepared("https://example.com/x")
    proxies = {"all": "proxy.local:3128"}
    pool = adapter.get_connection_with_tls_context(request, False, proxies)
    proxy = [pool.proxy.scheme, pool.proxy.host, pool.proxy.port]
    return [pool.scheme, pool.host, pool.port, proxy, sorted(adapter.proxy_manager)]


def scenario_get_connection_upper_case_scheme_and_host():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        pool = HTTPAdapter().get_connection("HTTPS://Example.COM/x")
    messages = [[w.category.__name__, str(w.message)] for w in caught]
    return [pool.scheme, pool.host, pool.port, messages]


def scenario_get_connection_warning_is_shown():
    pool = HTTPAdapter().get_connection("http://example.com:8080/x", {})
    return [pool.scheme, pool.host, pool.port]


def scenario_state_after_init_poolmanager_called_twice():
    adapter = HTTPAdapter(pool_connections=4, pool_maxsize=5, pool_block=True)
    adapter.init_poolmanager(1, 2)
    adapter.init_poolmanager(7, 8, block=True, timeout=3)
    kwargs = sorted(adapter.poolmanager.connection_pool_kw.items())
    return [plain_state(adapter), kwargs]


def scenario_state_after_pickle_of_adapter_with_proxy_manager():
    adapter = HTTPAdapter(max_retries=2, pool_block=True)
    adapter.proxy_manager_for("http://proxy.local:3128")
    restored = pickle.loads(pickle.dumps(adapter))
    return [plain_state(restored), sorted(restored.proxy_manager)]


def scenario_setstate_with_partial_state():
    adapter = HTTPAdapter(pool_connections=4, pool_maxsize=5, pool_block=True)
    adapter.__setstate__({"_pool_maxsize": 9})
    kwargs = sorted(adapter.poolmanager.connection_pool_kw.items())
    return [plain_state(adapter), kwargs]


def scenario_cert_verify_https_bundle_path_missing():
    adapter = HTTPAdapter()
    request = prepared("https://example.com/x")
    pool = adapter.get_connection_with_tls_context(request, False)
    return adapter.cert_verify(pool, request.url, "/nonexistent-dir/ca.pem", None)


def scenario_cert_verify_cert_and_key_both_missing():
    adapter = HTTPAdapter()
    request = prepared("https://example.com/x")
    pool = adapter.get_connection_with_tls_context(request, False)
    cert = ("/nonexistent-dir/client.crt", "/nonexistent-dir/client.key")
    return adapter.cert_verify(pool, request.url, False, cert)


def scenario_send_timeout_tuple_of_four():
    request = prepared("http://127.0.0.1:1/x")
    return HTTPAdapter().send(request, timeout=(1, 2, 3, 4))


def scenario_send_timeout_tuple_with_string():
    request = prepared("http://127.0.0.1:1/x")
    return HTTPAdapter().send(request, timeout=(1, "two"))


def scenario_send_https_with_missing_ca_bundle_and_missing_cert():
    request = prepared("https://127.0.0.1:1/x")
    cert = "/nonexistent-dir/client.pem"
    return HTTPAdapter().send(request, verify="/nonexistent-dir/ca.pem", cert=cert)


def scenario_send_http_with_missing_client_cert():
    request = prepared("http://127.0.0.1:1/x")
    return HTTPAdapter().send(request, cert="/nonexistent-dir/client.pem")


def scenario_send_proxy_url_without_host():
    request = prepared("http://127.0.0.1:1/x")
    return HTTPAdapter().send(request, proxies={"all": "http://:8080"})


def scenario_close_called_twice_then_pool_requested():
    adapter = HTTPAdapter()
    request = prepared("http://example.com/x")
    adapter.get_connection_with_tls_context(request, True)
    adapter.close()
    adapter.close()
    before = len(adapter.poolmanager.pools)
    pool = adapter.get_connection_with_tls_context(request, True)
    return [before, len(adapter.poolmanager.pools), pool.host, pool.port]
