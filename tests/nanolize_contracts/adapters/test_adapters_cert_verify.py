"""HTTPAdapter.cert_verify: the TLS settings it puts on a connection pool."""

import pytest

import requests
from requests.adapters import HTTPAdapter

CA_MESSAGE = "Could not find a suitable TLS CA certificate bundle, invalid path: "
CERT_MESSAGE = "Could not find the TLS certificate file, invalid path: "
KEY_MESSAGE = "Could not find the TLS key file, invalid path: "


def pool_for(adapter, url):
    request = requests.Request("GET", url).prepare()
    return adapter.get_connection_with_tls_context(request, False)


def touch(path):
    path.write_text("", encoding="utf-8")
    return str(path)


def test_https_with_verify_true_requires_the_default_ca_bundle():
    adapter = HTTPAdapter()
    pool = pool_for(adapter, "https://example.com/")
    assert pool.cert_reqs == "CERT_NONE"

    assert adapter.cert_verify(pool, "https://example.com/", True, None) is None

    assert pool.cert_reqs == "CERT_REQUIRED"
    assert pool.ca_certs == requests.certs.where()
    assert pool.cert_file is None
    assert pool.key_file is None


@pytest.mark.parametrize("verify", [False, None, ""])
def test_https_without_verification_requires_no_certificate(verify):
    adapter = HTTPAdapter()
    pool = pool_for(adapter, "https://example.com/")
    adapter.cert_verify(pool, "https://example.com/", True, None)
    assert pool.cert_reqs == "CERT_REQUIRED"

    adapter.cert_verify(pool, "https://example.com/", verify, None)

    assert pool.cert_reqs == "CERT_NONE"
    assert pool.ca_certs is None
    assert pool.ca_cert_dir is None


@pytest.mark.parametrize("verify", [True, False, "/nonexistent/ca.pem"])
def test_plain_http_never_verifies(verify):
    adapter = HTTPAdapter()
    pool = pool_for(adapter, "http://example.com/")
    adapter.cert_verify(pool, "http://example.com/", verify, None)
    assert pool.cert_reqs == "CERT_NONE"
    assert pool.ca_certs is None
    assert pool.ca_cert_dir is None


def test_verify_path_to_a_bundle_file_and_to_a_directory(tmp_path):
    adapter = HTTPAdapter()
    bundle = touch(tmp_path / "ca.pem")

    pool = pool_for(adapter, "https://example.com/")
    # the scheme of the URL is compared without regard to case
    adapter.cert_verify(pool, "HTTPS://example.com/", bundle, None)
    assert pool.cert_reqs == "CERT_REQUIRED"
    assert pool.ca_certs == bundle
    assert pool.ca_cert_dir is None

    other = pool_for(adapter, "https://other.example/")
    adapter.cert_verify(other, "https://other.example/", str(tmp_path), None)
    assert other.cert_reqs == "CERT_REQUIRED"
    assert other.ca_cert_dir == str(tmp_path)
    assert other.ca_certs is None


def test_verify_path_that_does_not_exist_is_refused(tmp_path):
    adapter = HTTPAdapter()
    pool = pool_for(adapter, "https://example.com/")
    missing = str(tmp_path / "missing.pem")
    with pytest.raises(OSError) as excinfo:
        adapter.cert_verify(pool, "https://example.com/", missing, None)
    assert str(excinfo.value) == CA_MESSAGE + missing
    # nothing was changed on the pool
    assert pool.cert_reqs == "CERT_NONE"
    assert pool.ca_certs is None


def test_client_certificate_as_one_path(tmp_path):
    adapter = HTTPAdapter()
    pool = pool_for(adapter, "https://example.com/")
    combined = touch(tmp_path / "client.pem")
    adapter.cert_verify(pool, "https://example.com/", True, combined)
    assert pool.cert_file == combined
    assert pool.key_file is None
    assert pool.cert_reqs == "CERT_REQUIRED"


def test_client_certificate_as_certificate_and_key(tmp_path):
    adapter = HTTPAdapter()
    cert = touch(tmp_path / "client.crt")
    key = touch(tmp_path / "client.key")

    pool = pool_for(adapter, "https://example.com/")
    adapter.cert_verify(pool, "https://example.com/", False, (cert, key))
    assert pool.cert_file == cert
    assert pool.key_file == key
    assert pool.cert_reqs == "CERT_NONE"

    # a key that is not given is left out
    other = pool_for(adapter, "https://other.example/")
    adapter.cert_verify(other, "https://other.example/", False, (cert, None))
    assert other.cert_file == cert
    assert other.key_file is None


@pytest.mark.parametrize("cert", [None, "", ()])
def test_no_client_certificate_leaves_the_pool_without_one(cert):
    adapter = HTTPAdapter()
    pool = pool_for(adapter, "https://example.com/")
    adapter.cert_verify(pool, "https://example.com/", False, cert)
    assert pool.cert_file is None
    assert pool.key_file is None


def test_client_certificate_file_that_does_not_exist_is_refused(tmp_path):
    adapter = HTTPAdapter()
    pool = pool_for(adapter, "https://example.com/")
    missing = str(tmp_path / "missing.crt")
    with pytest.raises(OSError) as excinfo:
        adapter.cert_verify(pool, "https://example.com/", False, missing)
    assert str(excinfo.value) == CERT_MESSAGE + missing

    # the certificate is looked at before the key
    missing_key = str(tmp_path / "missing.key")
    with pytest.raises(OSError) as excinfo:
        adapter.cert_verify(pool, "https://example.com/", False, (missing, missing_key))
    assert str(excinfo.value) == CERT_MESSAGE + missing


def test_client_key_file_that_does_not_exist_is_refused(tmp_path):
    adapter = HTTPAdapter()
    pool = pool_for(adapter, "https://example.com/")
    cert = touch(tmp_path / "client.crt")
    missing_key = str(tmp_path / "missing.key")
    with pytest.raises(OSError) as excinfo:
        adapter.cert_verify(pool, "https://example.com/", False, (cert, missing_key))
    assert str(excinfo.value) == KEY_MESSAGE + missing_key


def test_client_certificate_is_checked_for_plain_http_too(tmp_path):
    adapter = HTTPAdapter()
    pool = pool_for(adapter, "http://example.com/")
    missing = str(tmp_path / "missing.crt")
    with pytest.raises(OSError) as excinfo:
        adapter.cert_verify(pool, "http://example.com/", True, missing)
    assert str(excinfo.value) == CERT_MESSAGE + missing
