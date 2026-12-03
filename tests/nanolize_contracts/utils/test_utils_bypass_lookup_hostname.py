import pytest

from requests.utils import should_bypass_proxies

PROXY_VARS = ("http_proxy", "https_proxy", "no_proxy", "ftp_proxy", "all_proxy")


def wider_forms(url, expected):
    """The forms of the host that carry more than the bare hostname or IP."""
    netloc = url.split("//", 1)[1].rstrip("/")
    forms = {netloc, netloc.rsplit("@", 1)[-1]}
    if "@" in netloc:
        forms.add(netloc.split("@", 1)[0] + "@" + expected)
    forms.discard(expected)
    return sorted(forms)


@pytest.mark.parametrize(
    "url, expected",
    (
        ("http://172.16.1.1/", "172.16.1.1"),
        ("http://172.16.1.1:5000/", "172.16.1.1"),
        ("http://user:pass@172.16.1.1", "172.16.1.1"),
        ("http://user:pass@172.16.1.1:5000", "172.16.1.1"),
        ("http://hostname/", "hostname"),
        ("http://hostname:5000/", "hostname"),
        ("http://user:pass@hostname", "hostname"),
        ("http://user:pass@hostname:5000", "hostname"),
    ),
)
def test_should_bypass_proxies_pass_only_hostname(url, expected, monkeypatch):
    """The bypass lookup of the platform should be made with a hostname or IP
    without a port number or auth credentials.

    The entries of the environment's no_proxy used here are ones that the
    lookup of the platform matches (it ignores case and a leading dot) and
    that the comparison made before it does not, so the result shows what
    the lookup was given.
    """
    for var in PROXY_VARS:
        monkeypatch.delenv(var, raising=False)
        monkeypatch.delenv(var.upper(), raising=False)

    # The lookup is given the bare hostname or IP: an entry that names it matches.
    monkeypatch.setenv("no_proxy", "." + expected.upper())
    assert should_bypass_proxies(url, no_proxy=None) is True

    # It is given neither the port nor the credentials: an entry that names
    # the host together with either of them does not match.
    forms = wider_forms(url, expected)
    extras = int("@" in url) + int(":5000" in url)
    assert len(forms) == (3 if extras == 2 else extras)
    for form in forms:
        monkeypatch.setenv("no_proxy", "." + form.upper())
        assert should_bypass_proxies(url, no_proxy=None) is False

    # Without an entry for the host the lookup finds nothing.
    monkeypatch.setenv("no_proxy", ".OTHER-" + expected.upper())
    assert should_bypass_proxies(url, no_proxy=None) is False
