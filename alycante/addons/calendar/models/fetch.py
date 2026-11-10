"""Download an ICS document without following a URL into a private network.

The host is resolved first. Loopback, private, link-local, multicast,
unspecified, and reserved addresses are refused, including an IPv4 address
hidden inside an IPv6-mapped address. The connection then uses one of the
addresses that was checked, so a later DNS answer cannot retarget it. Each
redirect is checked the same way. The body is capped and the request times out.
"""

from __future__ import annotations

import ipaddress
import socket
import ssl
from collections.abc import Callable
from dataclasses import dataclass
from http import client as http_client
from urllib.parse import urljoin, urlsplit

from alycante.exceptions import ValidationError
from alycante.i18n import _

TIMEOUT_SECONDS = 15
MAX_BYTES = 5 * 1024 * 1024
MAX_REDIRECTS = 5
_USER_AGENT = "Alycante-Calendar"


@dataclass(frozen=True)
class FetchTarget:
    """One checked request: the public address to connect to, and the original host."""

    url: str
    scheme: str
    host: str
    ip: str
    port: int
    path: str
    host_header: str
    host_is_ip: bool


Transport = Callable[[FetchTarget], tuple[int, str | None, bytes]]


def fetch_ics(url: str, *, transport: Transport | None = None) -> bytes:
    """Return the body of *url*. Raise ``ValidationError`` when the fetch is refused."""
    reader = transport or _read_http
    current = url
    redirects = 0
    while True:
        target = validate_fetch_target(current)
        try:
            status, location, body = reader(target)
        except ValidationError:
            raise
        except TimeoutError as exc:
            raise ValidationError(_("Calendar download timed out.")) from exc
        except (OSError, http_client.HTTPException) as exc:
            raise ValidationError(_("Calendar download failed.")) from exc
        if status in {301, 302, 303, 307, 308}:
            if not location:
                raise ValidationError(_("Calendar download failed."))
            redirects += 1
            if redirects > MAX_REDIRECTS:
                raise ValidationError(_("Calendar feed has too many redirects."))
            current = urljoin(target.url, location)
            continue
        if status != 200:
            raise ValidationError(
                _("Calendar download failed (HTTP %(status)s).") % {"status": status}
            )
        if len(body) > MAX_BYTES:
            raise ValidationError(_("Calendar download is too large."))
        return body


def validate_fetch_target(url: str) -> FetchTarget:
    """Resolve *url* and refuse a non-public address. Do not connect."""
    parts = urlsplit(url.strip())
    if parts.scheme not in {"http", "https"}:
        raise ValidationError(_("Calendar URL must use HTTP or HTTPS."))
    host = parts.hostname
    if not host:
        raise ValidationError(_("Calendar URL host is missing."))
    if _blocked_hostname(host):
        raise ValidationError(_("Calendar URL resolves to a blocked address."))
    try:
        explicit_port = parts.port
    except ValueError as exc:
        raise ValidationError(_("Calendar URL is invalid.")) from exc
    port = explicit_port or (443 if parts.scheme == "https" else 80)
    addresses = _addresses_for(host, port)
    if not addresses or any(_is_blocked(addr) for addr in addresses):
        raise ValidationError(_("Calendar URL resolves to a blocked address."))
    chosen = addresses[0]
    path = parts.path or "/"
    if parts.query:
        path = f"{path}?{parts.query}"
    return FetchTarget(
        url=parts._replace(fragment="").geturl(),
        scheme=parts.scheme,
        host=host,
        ip=str(chosen),
        port=port,
        path=path,
        host_header=_host_header(host, port, parts.scheme),
        host_is_ip=_is_ip_literal(host),
    )


def _host_header(host: str, port: int, scheme: str) -> str:
    name = f"[{host}]" if ":" in host else host
    default_port = 443 if scheme == "https" else 80
    if port == default_port:
        return name
    return f"{name}:{port}"


def _addresses_for(host: str, port: int) -> list[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    literal = _literal_addresses(host)
    if literal is not None:
        return literal
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValidationError(_("Calendar URL could not be resolved.")) from exc
    found: list[ipaddress.IPv4Address | ipaddress.IPv6Address] = []
    seen: set[str] = set()
    for info in infos:
        raw = str(info[4][0]).split("%", 1)[0]
        try:
            addr = _unwrap(ipaddress.ip_address(raw))
        except ValueError as exc:
            raise ValidationError(_("Calendar URL could not be resolved.")) from exc
        key = str(addr)
        if key in seen:
            continue
        seen.add(key)
        found.append(addr)
    if not found:
        raise ValidationError(_("Calendar URL could not be resolved."))
    return found


def _literal_addresses(
    host: str,
) -> list[ipaddress.IPv4Address | ipaddress.IPv6Address] | None:
    try:
        return [_unwrap(ipaddress.ip_address(host))]
    except ValueError:
        pass
    if host.isdigit():
        raise ValidationError(_("Calendar URL resolves to a blocked address."))
    try:
        packed = socket.inet_aton(host)
    except OSError:
        return None
    return [_unwrap(ipaddress.ip_address(socket.inet_ntoa(packed)))]


def _unwrap(
    addr: ipaddress.IPv4Address | ipaddress.IPv6Address,
) -> ipaddress.IPv4Address | ipaddress.IPv6Address:
    mapped = getattr(addr, "ipv4_mapped", None)
    if mapped is not None:
        return mapped
    return addr


def _is_blocked(addr: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return bool(
        addr.is_loopback
        or addr.is_private
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_unspecified
        or addr.is_reserved
    )


def _blocked_hostname(host: str) -> bool:
    name = host.rstrip(".").lower()
    return name == "localhost" or name.endswith(".localhost")


def _is_ip_literal(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


def _read_http(target: FetchTarget) -> tuple[int, str | None, bytes]:
    try:
        sock = socket.create_connection((target.ip, target.port), timeout=TIMEOUT_SECONDS)
    except TimeoutError as exc:
        raise ValidationError(_("Calendar download timed out.")) from exc
    except OSError as exc:
        raise ValidationError(_("Calendar download failed.")) from exc
    sock.settimeout(TIMEOUT_SECONDS)
    try:
        if target.scheme == "https":
            context = ssl.create_default_context()
            server_hostname = None if target.host_is_ip else target.host
            sock = context.wrap_socket(sock, server_hostname=server_hostname)
        conn = http_client.HTTPConnection(target.host, target.port, timeout=TIMEOUT_SECONDS)
        conn.sock = sock
        conn.request(
            "GET",
            target.path,
            headers={
                "Host": target.host_header,
                "User-Agent": _USER_AGENT,
                "Accept": "text/calendar, text/plain, */*",
                "Connection": "close",
            },
        )
        response = conn.getresponse()
        body = _limited_body(response)
        return response.status, response.getheader("Location"), body
    except ValidationError:
        raise
    except TimeoutError as exc:
        raise ValidationError(_("Calendar download timed out.")) from exc
    except (OSError, http_client.HTTPException) as exc:
        raise ValidationError(_("Calendar download failed.")) from exc
    finally:
        sock.close()


def _limited_body(response: http_client.HTTPResponse) -> bytes:
    length = response.getheader("Content-Length")
    if length is not None and length.isdigit() and int(length) > MAX_BYTES:
        raise ValidationError(_("Calendar download is too large."))
    body = response.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValidationError(_("Calendar download is too large."))
    return body
