"""Keeps requests away from private and reserved addresses, redirects included."""

import ipaddress
import socket
from urllib.parse import urljoin
from urllib.parse import urlparse

import requests


MAX_REDIRECTS = 10

_PRIVATE_MSG = "Requests to private or reserved addresses are not allowed."


class BlockedURLError(ValueError):
    """The address, or one it redirects to, isn't one we fetch."""


class UnresolvedURLError(BlockedURLError):
    """The name has no address right now."""


def _is_public(address: str) -> bool:
    ip = ipaddress.ip_address(address.split("%", maxsplit=1)[0])
    # ::ffff:127.0.0.1 and 64:ff9b::7f00:1 are other spellings of an IPv4 address
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        elif ip in ipaddress.ip_network("64:ff9b::/96"):
            ip = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
        elif ip.sixtofour:
            ip = ip.sixtofour
    return ip.is_global and not ip.is_multicast


def validate_url(url: str) -> None:
    """Raise BlockedURLError unless *url* is http(s) and every address is public."""
    try:
        parsed = urlparse(url)
        hostname = parsed.hostname
    except ValueError:
        msg = "That address can't be read."
        raise BlockedURLError(msg) from None
    if parsed.scheme not in ("http", "https"):
        msg = "Only http and https URLs are allowed."
        raise BlockedURLError(msg)
    if not hostname:
        msg = "URL must have a valid hostname."
        raise BlockedURLError(msg)
    try:
        addr_infos = socket.getaddrinfo(hostname, None)
    except (OSError, UnicodeError):
        msg = "Unable to resolve hostname."
        raise UnresolvedURLError(msg) from None
    if not addr_infos or not all(_is_public(str(info[4][0])) for info in addr_infos):
        raise BlockedURLError(_PRIVATE_MSG)


def safe_get(url: str, headers: dict[str, str], timeout: float) -> requests.Response:
    """Like requests.get, but checks the address again at every redirect."""
    for _ in range(MAX_REDIRECTS + 1):
        try:
            validate_url(url)
        except UnresolvedURLError as exc:  # an outage, so the next strategy gets a turn
            raise requests.ConnectionError(str(exc)) from exc
        response = requests.get(
            url, headers=headers, timeout=timeout, allow_redirects=False
        )
        location = response.headers.get("Location")
        if response.status_code not in (301, 302, 303, 307, 308) or not location:
            return response
        response.close()
        url = urljoin(url, location)
    msg = f"More than {MAX_REDIRECTS} redirects"
    raise requests.TooManyRedirects(msg)
