"""The Content-Length a prepared request gets for bytes and for text data."""

import pytest

import requests
from requests.compat import is_urllib3_1

# The original tests take the address of a local test server from a fixture
# and never send the request: the address only has to be an HTTP URL.
POST_URL = "http://127.0.0.1:8080/post"


def test_content_length_for_bytes_data():
    data = "This is a string containing multi-byte UTF-8 ☃️"
    encoded_data = data.encode("utf-8")
    length = str(len(encoded_data))
    req = requests.Request("POST", POST_URL, data=encoded_data)
    p = req.prepare()

    assert p.headers["Content-Length"] == length


@pytest.mark.skipif(
    is_urllib3_1,
    reason="urllib3 2.x encodes all strings to utf-8, urllib3 1.x uses latin-1",
)
def test_content_length_for_string_data_counts_bytes():
    data = "This is a string containing multi-byte UTF-8 ☃️"
    length = str(len(data.encode("utf-8")))
    req = requests.Request("POST", POST_URL, data=data)
    p = req.prepare()

    assert p.headers["Content-Length"] == length
