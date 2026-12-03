"""Bodies and files sent with requests.post, taken over from tests/test_requests.py.

Where the original opens the repository's requirements-dev.txt as the file to
upload, these tests upload a small text file of their own under tmp_path.
"""

import pytest

import requests
from requests.compat import MutableMapping, urljoin


@pytest.fixture(autouse=True)
def clean_proxy_environ(monkeypatch):
    """Remove proxy related environment variables for every test."""
    proxy_vars = ("http_proxy", "https_proxy", "no_proxy", "ftp_proxy", "all_proxy")
    for var in proxy_vars:
        monkeypatch.delenv(var, raising=False)
        monkeypatch.delenv(var.upper(), raising=False)


@pytest.fixture
def httpbin_url(httpbin):
    """URL builder for the local httpbin server, with or without the repository's conftest."""
    base = getattr(httpbin, "url", None)
    if base is None:
        base = httpbin()
    base = base.rstrip("/") + "/"

    def inner(*suffix):
        return urljoin(base, "/".join(suffix))

    return inner


@pytest.fixture
def upload_path(tmp_path):
    path = tmp_path / "requirements-dev.txt"
    path.write_text("pytest>=3\ntrustme\n", encoding="utf-8")
    return path


def test_postbin_get_post_files(httpbin_url, upload_path):
    url = httpbin_url("post")
    requests.post(url).raise_for_status()

    post1 = requests.post(url, data={"some": "data"})
    assert post1.status_code == 200

    with open(upload_path, encoding="utf-8") as f:
        post2 = requests.post(url, files={"some": f})
    assert post2.status_code == 200

    post4 = requests.post(url, data='[{"some": "json"}]')
    assert post4.status_code == 200

    with pytest.raises(ValueError):
        requests.post(url, files=["bad file data"])


def test_invalid_files_input(httpbin_url):
    url = httpbin_url("post")
    post = requests.post(url, files={"random-file-1": None, "random-file-2": 1})
    assert b'name="random-file-1"' not in post.request.body
    assert b'name="random-file-2"' in post.request.body


def test_postbin_seeked_object_with_no_iter(httpbin_url):
    class TestStream:
        def __init__(self, data):
            self.data = data.encode()
            self.length = len(self.data)
            self.index = 0

        def __len__(self):
            return self.length

        def read(self, size=None):
            if size:
                ret = self.data[self.index : self.index + size]
                self.index += size
            else:
                ret = self.data[self.index :]
                self.index = self.length
            return ret

        def tell(self):
            return self.index

        def seek(self, offset, where=0):
            if where == 0:
                self.index = offset
            elif where == 1:
                self.index += offset
            elif where == 2:
                self.index = self.length + offset

    test = TestStream("test")
    post1 = requests.post(httpbin_url("post"), data=test)
    assert post1.status_code == 200
    assert post1.json()["data"] == "test"

    test = TestStream("test")
    test.seek(2)
    post2 = requests.post(httpbin_url("post"), data=test)
    assert post2.status_code == 200
    assert post2.json()["data"] == "st"


def test_postbin_get_post_files_with_data(httpbin_url, upload_path):
    url = httpbin_url("post")
    requests.post(url).raise_for_status()

    post1 = requests.post(url, data={"some": "data"})
    assert post1.status_code == 200

    with open(upload_path, encoding="utf-8") as f:
        post2 = requests.post(url, data={"some": "data"}, files={"some": f})
    assert post2.status_code == 200

    post4 = requests.post(url, data='[{"some": "json"}]')
    assert post4.status_code == 200

    with pytest.raises(ValueError):
        requests.post(url, files=["bad file data"])


def test_post_with_custom_mapping(httpbin_url):
    class CustomMapping(MutableMapping):
        def __init__(self, *args, **kwargs):
            self.data = dict(*args, **kwargs)

        def __delitem__(self, key):
            del self.data[key]

        def __getitem__(self, key):
            return self.data[key]

        def __setitem__(self, key, value):
            self.data[key] = value

        def __iter__(self):
            return iter(self.data)

        def __len__(self):
            return len(self.data)

    data = CustomMapping({"some": "data"})
    url = httpbin_url("post")
    found_json = requests.post(url, data=data).json().get("form")
    assert found_json == {"some": "data"}


def test_conflicting_post_params(httpbin_url, upload_path):
    url = httpbin_url("post")
    with open(upload_path, encoding="utf-8") as f:
        with pytest.raises(ValueError):
            requests.post(url, data='[{"some": "data"}]', files={"some": f})
