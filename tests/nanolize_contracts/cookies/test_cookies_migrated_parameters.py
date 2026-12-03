"""The original test of the keywords that ``RequestsCookieJar.set`` takes."""

from requests.cookies import RequestsCookieJar


def test_cookie_parameters():
    key = "some_cookie"
    value = "some_value"
    secure = True
    domain = "test.com"
    rest = {"HttpOnly": True}

    jar = RequestsCookieJar()
    jar.set(key, value, secure=secure, domain=domain, rest=rest)

    assert len(jar) == 1
    assert "some_cookie" in jar

    cookie = list(jar)[0]
    assert cookie.secure == secure
    assert cookie.domain == domain
    assert cookie.get_nonstandard_attr("HttpOnly") == rest["HttpOnly"]
