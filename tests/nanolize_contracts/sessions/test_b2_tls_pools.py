"""Connection pools of a session by TLS settings."""

import pathlib
import threading

import pytest

import requests

CERTS = pathlib.Path(__file__).resolve().parents[2] / "certs"


def cert_path(*parts):
    return str(CERTS.joinpath(*parts))


def tls_server(close_server, seen=None, **kwargs):
    """The original tests' TLS server, answering each connection with 200."""
    from tests.testserver.server import TLSServer, consume_socket_content

    def response_handler(sock):
        if seen is not None:
            seen.append(sock.getpeercert())
        consume_socket_content(sock, timeout=0.5)
        sock.send(
            b"HTTP/1.1 200 OK\r\n"
            b"Content-Length: 18\r\n\r\n"
            b'\xff\xfe{\x00"\x00K0"\x00=\x00"\x00\xab0"\x00\r\n'
        )

    return TLSServer(
        handler=response_handler, wait_to_close_event=close_server, **kwargs
    )


def test_different_connection_pool_for_tls_settings_verify_True():
    s = requests.Session()
    close_server = threading.Event()
    server = tls_server(
        close_server,
        requests_to_handle=3,
        cert_chain=cert_path("expired", "server", "server.pem"),
        keyfile=cert_path("expired", "server", "server.key"),
    )

    with server as (host, port):
        url = f"https://{host}:{port}"
        r1 = s.get(url, verify=False)
        assert r1.status_code == 200

        # Cannot verify self-signed certificate
        with pytest.raises(requests.exceptions.SSLError):
            s.get(url)

        close_server.set()
    assert 2 == len(s.adapters["https://"].poolmanager.pools)


def test_different_connection_pool_for_tls_settings_verify_bundle_expired_cert():
    s = requests.Session()
    close_server = threading.Event()
    server = tls_server(
        close_server,
        requests_to_handle=3,
        cert_chain=cert_path("expired", "server", "server.pem"),
        keyfile=cert_path("expired", "server", "server.key"),
    )

    with server as (host, port):
        url = f"https://{host}:{port}"
        r1 = s.get(url, verify=False)
        assert r1.status_code == 200

        # Has right trust bundle, but certificate expired
        with pytest.raises(requests.exceptions.SSLError):
            s.get(url, verify=cert_path("expired", "ca", "ca.crt"))

        close_server.set()
    assert 2 == len(s.adapters["https://"].poolmanager.pools)


def test_different_connection_pool_for_tls_settings_verify_bundle_unexpired_cert():
    s = requests.Session()
    close_server = threading.Event()
    server = tls_server(
        close_server,
        requests_to_handle=3,
        cert_chain=cert_path("valid", "server", "server.pem"),
        keyfile=cert_path("valid", "server", "server.key"),
    )

    with server as (host, port):
        url = f"https://{host}:{port}"
        r1 = s.get(url, verify=False)
        assert r1.status_code == 200

        r2 = s.get(url, verify=cert_path("valid", "ca", "ca.crt"))
        assert r2.status_code == 200

        close_server.set()
    assert 2 == len(s.adapters["https://"].poolmanager.pools)


def test_different_connection_pool_for_mtls_settings():
    client_certs = []

    s = requests.Session()
    close_server = threading.Event()
    server = tls_server(
        close_server,
        seen=client_certs,
        requests_to_handle=2,
        cert_chain=cert_path("expired", "server", "server.pem"),
        keyfile=cert_path("expired", "server", "server.key"),
        mutual_tls=True,
        cacert=cert_path("expired", "ca", "ca.crt"),
    )

    cert = (
        cert_path("mtls", "client", "client.pem"),
        cert_path("mtls", "client", "client.key"),
    )
    with server as (host, port):
        url = f"https://{host}:{port}"
        r1 = s.get(url, verify=False, cert=cert)
        assert r1.status_code == 200
        with pytest.raises(requests.exceptions.SSLError):
            s.get(url, cert=cert)
        close_server.set()

    assert client_certs
    assert client_certs[-1] is not None
