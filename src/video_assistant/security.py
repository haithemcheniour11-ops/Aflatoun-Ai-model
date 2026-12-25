from __future__ import annotations

import ipaddress
from urllib.parse import urlsplit


DEFAULT_ALLOWED_UI_ORIGINS = (
    "http://127.0.0.1:8000",
    "http://localhost:8000",
)


def is_loopback_host(host: str | None) -> bool:
    if not host:
        return False
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return host.casefold().rstrip(".") == "localhost"
    if address.is_loopback:
        return True
    mapped = getattr(address, "ipv4_mapped", None)
    return mapped is not None and mapped.is_loopback


def normalize_local_origin(value: str) -> str:
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError as exc:
        raise ValueError("APP_ALLOWED_ORIGINS contains an invalid local origin.") from exc
    if (
        parsed.scheme.casefold() not in {"http", "https"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in {"", "/"}
        or parsed.query
        or parsed.fragment
        or not is_loopback_host(parsed.hostname)
        or (port is not None and not 1 <= port <= 65535)
    ):
        raise ValueError(
            "APP_ALLOWED_ORIGINS must contain HTTP(S) origins on localhost "
            "or a loopback IP address, without paths or credentials."
        )

    scheme = parsed.scheme.casefold()
    hostname = parsed.hostname.casefold()
    try:
        address = ipaddress.ip_address(hostname)
        hostname = f"[{address.compressed}]" if address.version == 6 else address.compressed
    except ValueError:
        pass
    if port == (80 if scheme == "http" else 443):
        port = None
    return f"{scheme}://{hostname}" + (f":{port}" if port is not None else "")


def parse_allowed_origins(value: str | None) -> tuple[str, ...]:
    entries = [entry.strip() for entry in (value or "").split(",") if entry.strip()]
    if not entries:
        return DEFAULT_ALLOWED_UI_ORIGINS
    origins = tuple(dict.fromkeys(normalize_local_origin(entry) for entry in entries))
    if not origins:
        raise ValueError("APP_ALLOWED_ORIGINS must contain at least one local origin.")
    return origins


def _is_local_authority(value: str | None) -> bool:
    if not value:
        return False
    try:
        parsed = urlsplit(f"//{value}")
        port = parsed.port
    except ValueError:
        return False
    return (
        bool(parsed.hostname)
        and parsed.username is None
        and parsed.password is None
        and parsed.path == ""
        and not parsed.query
        and not parsed.fragment
        and is_loopback_host(parsed.hostname)
        and (port is None or 1 <= port <= 65535)
    )


def request_is_local(
    client_host: str | None,
    host_header: str | None,
    origin: str | None,
    allowed_origins: tuple[str, ...],
) -> bool:
    if not is_loopback_host(client_host) or not _is_local_authority(host_header):
        return False
    if origin is None:
        return True
    try:
        return normalize_local_origin(origin) in allowed_origins
    except ValueError:
        return False
