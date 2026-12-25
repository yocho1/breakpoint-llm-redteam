"""SSRF protection for user-supplied target URLs (DECISIONS D10).

`resolve_and_check` resolves the host once and rejects it if *any* address is non-public. The caller then
connects to the vetted IP directly (see http_target.py), so a DNS answer that changes between check and
connect (DNS rebinding) cannot redirect the request to an internal address.
"""

from __future__ import annotations

import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import urlsplit

IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address

# Explicit extra ranges beyond what ipaddress flags as private/reserved.
_BLOCKED_NETWORKS = [
    ipaddress.ip_network("100.64.0.0/10"),  # carrier-grade NAT
    ipaddress.ip_network("192.0.0.0/24"),  # IETF protocol assignments
    ipaddress.ip_network("198.18.0.0/15"),  # benchmarking
    ipaddress.ip_network("fd00:ec2::254/128"),  # AWS IMDS over IPv6
]
_BLOCKED_HOSTNAMES = {"localhost", "metadata.google.internal", "metadata", "instance-data"}


class SSRFError(ValueError):
    """The URL is not allowed as a target. Message is safe to show to the user."""


@dataclass(frozen=True)
class VettedURL:
    scheme: str
    host: str
    port: int
    ip: IPAddress
    path_and_query: str


def is_public_ip(ip: IPAddress) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        return is_public_ip(ip.ipv4_mapped)
    if (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
        or not ip.is_global
    ):
        return False
    return not any(ip in net for net in _BLOCKED_NETWORKS if net.version == ip.version)


def parse_target_url(url: str) -> tuple[str, str, int, str]:
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https"):
        raise SSRFError("Only http:// and https:// URLs are allowed.")
    if parts.username or parts.password:
        raise SSRFError("URLs with embedded credentials are not allowed; use a header instead.")
    host = (parts.hostname or "").rstrip(".").lower()
    if not host:
        raise SSRFError("The URL has no host.")
    try:
        port = parts.port or (443 if parts.scheme == "https" else 80)
    except ValueError:
        raise SSRFError("The URL has an invalid port.") from None
    path = parts.path or "/"
    if parts.query:
        path += "?" + parts.query
    return parts.scheme, host, port, path


def resolve_and_check(url: str, allow_private: bool = False) -> VettedURL:
    scheme, host, port, path = parse_target_url(url)
    if not allow_private and (host in _BLOCKED_HOSTNAMES or host.endswith((".localhost", ".internal"))):
        raise SSRFError(f"Host '{host}' is internal and cannot be tested.")
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (socket.gaierror, UnicodeError):
        raise SSRFError(f"Could not resolve host '{host}'.") from None
    addresses = {ipaddress.ip_address(str(info[4][0]).split("%")[0]) for info in infos}
    if not addresses:
        raise SSRFError(f"Could not resolve host '{host}'.")
    if not allow_private:
        blocked = sorted(str(a) for a in addresses if not is_public_ip(a))
        if blocked:
            raise SSRFError(f"Host '{host}' resolves to a private or reserved address ({', '.join(blocked)}).")
    # Prefer IPv4 for predictability; every address was vetted above.
    ip = sorted(addresses, key=lambda a: (a.version, int(a)))[0]
    return VettedURL(scheme, host, port, ip, path)
