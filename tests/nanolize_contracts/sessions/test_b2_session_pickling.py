"""A pickled session still sends; stands for test_session_pickling."""

import pickle

import requests
from requests.compat import getproxies


def test_session_pickling(httpbin):
    r = requests.Request("GET", httpbin("get"))
    s = requests.Session()

    s = pickle.loads(pickle.dumps(s))
    s.proxies = getproxies()

    r = s.send(r.prepare())
    assert r.status_code == 200
