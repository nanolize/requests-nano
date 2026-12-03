import os

from requests import sessions
from requests.utils import (
    address_in_network,
    dotted_netmask,
    get_environ_proxies,
    get_netrc_auth,
    is_ipv4_address,
    is_valid_cidr,
    select_proxy,
    set_environ,
    should_bypass_proxies,
)


def write_netrc(tmp_path, text):
    path = tmp_path / "netrc"
    path.write_text(text, encoding="utf-8", newline="\n")
    return str(path)


def scenario_netmask_for_every_prefix_length():
    return [dotted_netmask(mask) for mask in range(33)]


def scenario_cidr_candidates_with_odd_masks_and_addresses():
    values = (
        "10.0.0.0/8",
        "10.0.0.0/08",
        "10.0.0.0/+8",
        "10.0.0.0/8.0",
        "10.0.0.0/",
        "10.0.0.0//8",
        "10.0.0/8",
        "300.0.0.0/8",
        "host/8",
        "::1/128",
        "10.0.0.0/32",
        "10.0.0.0/33",
    )
    return [is_valid_cidr(value) for value in values]


def scenario_ipv4_candidates_with_ports_and_ipv6():
    values = ("10.0.0.1", "10.0.0.1:80", "::1", "[::1]", "10.0.0.256", "a.b.c.d")
    return [is_ipv4_address(value) for value in values]


def scenario_network_membership_at_the_edges_of_a_22_bit_network():
    addresses = ("172.16.3.255", "172.16.4.0", "172.16.7.255", "172.16.8.0")
    return [address_in_network(address, "172.16.4.0/22") for address in addresses]


def scenario_network_membership_for_one_and_thirty_two_bits():
    return [
        address_in_network("0.0.0.0", "100.0.0.0/1"),
        address_in_network("200.0.0.0", "100.0.0.0/1"),
        address_in_network("255.255.255.255", "255.255.255.255/32"),
        address_in_network("255.255.255.254", "255.255.255.255/32"),
        address_in_network("255.255.255.254", "255.255.255.255/31"),
    ]


def scenario_environ_variable_set_inside_nested_blocks():
    shown = [os.environ.get("UTILS_SCENARIO_VAR")]
    with set_environ("UTILS_SCENARIO_VAR", "outer"):
        shown.append(os.environ.get("UTILS_SCENARIO_VAR"))
        with set_environ("UTILS_SCENARIO_VAR", None):
            shown.append(os.environ.get("UTILS_SCENARIO_VAR"))
        with set_environ("UTILS_SCENARIO_VAR", "inner"):
            shown.append(os.environ.get("UTILS_SCENARIO_VAR"))
        shown.append(os.environ.get("UTILS_SCENARIO_VAR"))
    shown.append(os.environ.get("UTILS_SCENARIO_VAR"))
    return shown


def scenario_environ_variable_restored_after_error_in_block():
    shown = []
    try:
        with set_environ("UTILS_SCENARIO_VAR", "during"):
            shown.append(os.environ.get("UTILS_SCENARIO_VAR"))
            raise RuntimeError("inside")
    except RuntimeError as error:
        shown.append(str(error))
    shown.append(os.environ.get("UTILS_SCENARIO_VAR"))
    return shown


def scenario_bypass_hosts_against_a_domain_entry_with_port():
    urls = (
        "http://example.com:6000/",
        "http://www.example.com:6000/path",
        "http://example.com:6001/",
        "http://example.com/",
        "https://example.com:6000/",
        "http://notexample.com:6000/",
    )
    return [should_bypass_proxies(url, no_proxy="example.com:6000") for url in urls]


def scenario_bypass_hosts_against_a_list_with_dots_spaces_and_case():
    no_proxy = " .Example.com , localhost,LOCAL.test ,, 10.1.2.3 "
    urls = (
        "http://example.com/",
        "http://www.example.com/",
        "http://EXAMPLE.COM/",
        "http://localhost:8000/",
        "http://local.test/",
        "http://sub.local.test/",
        "http://10.1.2.3/",
        "http://10.1.2.4/",
    )
    return [should_bypass_proxies(url, no_proxy=no_proxy) for url in urls]


def scenario_bypass_addresses_against_networks_and_plain_addresses():
    no_proxy = "192.168.0.0/24, 127.0.0.1, 172.16.1.1, 10.0.0.0/33"
    urls = (
        "http://192.168.0.1/",
        "http://192.168.0.255:5000/",
        "http://192.168.1.1/",
        "http://127.0.0.1:8080/",
        "http://127.0.0.2/",
        "http://user:pass@172.16.1.1:5000/",
        "http://172.16.1.12/",
        "http://10.0.0.1/",
    )
    return [should_bypass_proxies(url, no_proxy=no_proxy) for url in urls]


def scenario_bypass_with_wildcard_and_empty_no_proxy_arguments():
    return [
        should_bypass_proxies("http://example.com/", no_proxy="*"),
        should_bypass_proxies("http://10.0.0.1/", no_proxy="*"),
        should_bypass_proxies("http://example.com/", no_proxy=""),
        should_bypass_proxies("http://example.com/", no_proxy=" , "),
    ]


def scenario_bypass_urls_without_a_host():
    urls = ("file:///tmp/x", "http://", "localhost:8000", "//", "data:text/plain,x")
    return [should_bypass_proxies(url, no_proxy="example.com") for url in urls]


def scenario_environ_proxies_empty_for_bypassed_urls():
    return [
        get_environ_proxies("http://example.com/", no_proxy="example.com"),
        get_environ_proxies("http://a.b.example.com:8080/", no_proxy=".example.com"),
        get_environ_proxies("http://192.168.0.7/", no_proxy="192.168.0.0/16"),
        get_environ_proxies("file:///tmp/x", no_proxy=None),
    ]


def scenario_proxy_selected_by_most_specific_key():
    proxies = {
        "http": "http://scheme.proxy",
        "http://special.example.com": "http://host.proxy",
        "all://other.example.com": "socks5://all-host.proxy",
        "all": "socks5://all.proxy",
    }
    urls = (
        "http://special.example.com/",
        "http://SPECIAL.example.com:8080/x",
        "http://plain.example.com/",
        "https://special.example.com/",
        "https://other.example.com/",
        "http://other.example.com/",
        "ftp://plain.example.com/",
        "file:///tmp/x",
        "http:///path",
        "",
    )
    return [select_proxy(url, proxies) for url in urls]


def scenario_proxy_selected_from_empty_and_missing_mappings():
    return [
        select_proxy("http://example.com/", None),
        select_proxy("http://example.com/", {}),
        select_proxy("http://example.com/", {"https://example.com": "x"}),
        select_proxy("http://example.com/", {"http://example.com/": "x"}),
        select_proxy("http://example.com/", {"all://example.com": "", "all": "a"}),
    ]


def scenario_netrc_entries_with_login_account_and_default(tmp_path):
    path = write_netrc(
        tmp_path,
        "machine one.example.com login user1 password pass1\n"
        "machine two.example.com account acct2 password pass2\n"
        "machine three.example.com login user3\n"
        "machine four.example.com login user4 account acct4 password pass4\n"
        "default login fallback password fallpass\n",
    )
    urls = (
        "http://one.example.com/",
        "https://two.example.com:8443/path",
        b"http://three.example.com/",
        "http://ignored:creds@four.example.com/",
        "http://five.example.com/",
        "one.example.com",
    )
    with set_environ("NETRC", path):
        return [get_netrc_auth(url) for url in urls] + [
            sessions.get_netrc_auth("http://one.example.com/")
        ]


def scenario_netrc_default_entry_without_credentials(tmp_path):
    path = write_netrc(
        tmp_path,
        "machine one.example.com login user1 password pass1\ndefault\n",
    )
    with set_environ("NETRC", path):
        return [
            get_netrc_auth("http://one.example.com/"),
            get_netrc_auth("http://other.example.com/"),
            get_netrc_auth("http://other.example.com/", raise_errors=True),
        ]


def scenario_netrc_file_missing_and_empty(tmp_path):
    empty = write_netrc(tmp_path, "")
    shown = []
    with set_environ("NETRC", str(tmp_path / "does-not-exist")):
        shown.append(get_netrc_auth("http://one.example.com/", raise_errors=True))
    with set_environ("NETRC", empty):
        shown.append(get_netrc_auth("http://one.example.com/", raise_errors=True))
    return shown


def scenario_netrc_malformed_file_errors_not_raised(tmp_path):
    path = write_netrc(tmp_path, "machine one.example.com login user1 bogus x\n")
    with set_environ("NETRC", path):
        return [
            get_netrc_auth("http://one.example.com/"),
            sessions.get_netrc_auth("http://one.example.com/", raise_errors=False),
        ]


def scenario_netrc_malformed_file_errors_raised(tmp_path):
    path = write_netrc(tmp_path, "machine one.example.com login user1 bogus x\n")
    with set_environ("NETRC", path):
        try:
            get_netrc_auth("http://one.example.com/", raise_errors=True)
        except Exception as error:
            return [type(error).__name__, isinstance(error, OSError)]
    return "no error"
