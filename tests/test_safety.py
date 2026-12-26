from importlib import import_module
from unittest.mock import MagicMock
from unittest.mock import patch

import pytest
import requests


safety = import_module("1337ft.safety")

NAMES = {
    "public.example": "93.184.216.34",
    "other.example": "8.8.8.8",
    "inside.example": "192.168.1.1",
}


@pytest.fixture(autouse=True)
def _names():
    def look_up(host, _port):
        if host == "gone.example":
            raise OSError
        address = NAMES.get(host, host)
        return [(0, 0, 0, "", (address, 0))]

    with patch("socket.getaddrinfo", side_effect=look_up):
        yield


def _answer(status=200, location=None):
    response = MagicMock(status_code=status, text="ok")
    response.headers = {"Location": location} if location else {}
    return response


def _get(url, *answers):
    with patch("requests.get", side_effect=answers) as mock_get:
        try:
            result = safety.safe_get(url, headers={}, timeout=1)
        except Exception as exc:
            result = exc
    assert all(call[1]["allow_redirects"] is False for call in mock_get.call_args_list)
    return result, [call[0][0] for call in mock_get.call_args_list]


@pytest.mark.parametrize(
    "target",
    [
        "http://127.0.0.1/",
        "http://inside.example/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/",
        "http://[::ffff:192.168.1.1]/",
        "http://[::]/",
        "http://0.0.0.0/",
        "http://100.64.0.1/",
        "file:///etc/passwd",
    ],
)
def test_redirect_to_a_private_address_is_refused(target):
    result, asked = _get("https://public.example/", _answer(302, target), _answer())
    assert isinstance(result, safety.BlockedURLError)
    assert asked == ["https://public.example/"]


def test_every_redirect_is_checked():
    result, asked = _get(
        "https://public.example/",
        _answer(301, "https://other.example/a"),
        _answer(307, "http://inside.example/"),
        _answer(),
    )
    assert isinstance(result, safety.BlockedURLError)
    assert len(asked) == 2


def test_ordinary_redirects_still_work():
    result, asked = _get(
        "https://public.example/a/b",
        _answer(302, "../c"),
        _answer(301, "https://other.example/"),
        _answer(),
    )
    assert result.text == "ok"
    assert asked == [
        "https://public.example/a/b",
        "https://public.example/c",
        "https://other.example/",
    ]


def test_a_redirect_loop_ends():
    loop = [_answer(302, "https://public.example/")] * 50
    result, asked = _get("https://public.example/", *loop)
    assert isinstance(result, requests.TooManyRedirects)
    assert len(asked) == safety.MAX_REDIRECTS + 1


def test_a_name_that_is_gone_lets_the_next_strategy_try():
    result, asked = _get("https://gone.example/")
    assert isinstance(result, requests.ConnectionError)
    assert asked == []


def test_one_private_answer_among_public_ones_is_refused():
    both = [(0, 0, 0, "", ("8.8.8.8", 0)), (0, 0, 0, "", ("10.0.0.5", 0))]
    with (
        patch("socket.getaddrinfo", return_value=both),
        pytest.raises(safety.BlockedURLError),
    ):
        safety.validate_url("https://public.example/")
