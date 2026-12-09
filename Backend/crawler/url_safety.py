import asyncio
import ipaddress
import socket
from urllib.parse import urlparse

import config


class UnsafeURLError(ValueError):
    pass


async def assert_public_url(url: str) -> None:
    """
    Users type the URL, and our server (and a real browser) will open it.
    Without this check someone could submit http://localhost:27017 or
    http://169.254.169.254/ (cloud metadata) and read internal resources.

    Raises UnsafeURLError unless every IP the hostname resolves to is public.

    Limits: does not defend against DNS rebinding, or a public site that
    redirects to a private address. Fine for now; harden before launch.
    """
    if config.ALLOW_PRIVATE_URLS:
        return

    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise UnsafeURLError("Only http and https URLs are supported.")

    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        infos = await asyncio.get_running_loop().getaddrinfo(
            parsed.hostname, port, type=socket.SOCK_STREAM
        )
    except socket.gaierror:
        raise UnsafeURLError(f"Could not resolve the hostname '{parsed.hostname}'.")

    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.version == 6 and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        if not ip.is_global:
            raise UnsafeURLError("That address points to a private or internal network and cannot be audited.")