"""Calls of the one-shot request functions that are refused before anything is sent."""

import requests


def scenario_get_url_without_scheme():
    return requests.get("hiwpefhipowhefopw")


def scenario_get_url_host_and_port_only():
    return requests.get("localhost:3128")


def scenario_get_url_host_port_and_path_only():
    return requests.get("localhost.localdomain:3128/")


def scenario_get_url_scheme_without_host():
    return requests.get("http://")


def scenario_get_url_host_starting_with_star():
    return requests.get("http://*example.com")


def scenario_get_url_host_starting_with_dot():
    return requests.get("http://.example.com")


def scenario_get_empty_url():
    return requests.get("")


def scenario_get_url_with_surrounding_whitespace_and_no_scheme():
    return requests.get("  example.com/path  ")


def scenario_get_unparsable_ipv6_host():
    return requests.get("http://fe80::5054:ff:fe5a:fc0", timeout=1)


def scenario_get_ftp_url():
    return requests.get("ftp://localhost/file.txt")


def scenario_head_url_without_scheme():
    return requests.head("example.com/path")


def scenario_options_url_without_scheme():
    return requests.options("example.com/path")


def scenario_delete_url_without_scheme():
    return requests.delete("example.com/path")


def scenario_put_url_without_scheme():
    return requests.put("example.com/path", "data")


def scenario_patch_url_without_scheme():
    send_patch = requests.patch
    return send_patch("example.com/path", "data")


def scenario_post_url_without_scheme():
    return requests.post("example.com/path", {"a": "b"}, {"k": "v"})


def scenario_request_url_without_scheme():
    return requests.request("GET", "example.com/path")


def scenario_request_url_without_scheme_and_params():
    return requests.request("get", "example.com/path", params={"q": "1"})


def scenario_post_string_data_with_files():
    return requests.post(
        "http://localhost:1/", data='[{"some": "data"}]', files={"some": "content"}
    )


def scenario_post_json_not_a_number():
    return requests.post("http://localhost:1/", json={"value": float("nan")})


def scenario_post_json_not_serializable():
    return requests.post("http://localhost:1/", None, {"value": {1, 2}})


def scenario_get_header_value_integer():
    return requests.get("http://localhost:1/", headers={"X-Count": 1})


def scenario_get_header_value_with_newline():
    return requests.get("http://localhost:1/", headers={"X-Probe": "a\nb"})


def scenario_get_timeout_tuple_of_three():
    return requests.get("http://localhost:1/", timeout=(1, 2, 3))


def scenario_get_proxy_url_without_host():
    return requests.get("http://localhost:1/", proxies={"http": "http://:8080"})


def scenario_get_proxy_url_with_three_slashes():
    return requests.get(
        "http://localhost:1/", proxies={"http": "http:///example.com:8080"}
    )


def scenario_request_without_url():
    return requests.request("GET")


def scenario_get_without_arguments():
    return requests.get()


def scenario_get_params_given_twice():
    return requests.get("http://localhost:1/", {"a": "1"}, params={"b": "2"})


def scenario_post_data_given_twice():
    return requests.post("http://localhost:1/", "x", data="y")
