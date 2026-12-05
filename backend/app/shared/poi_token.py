from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import time
from collections.abc import Mapping
from dataclasses import dataclass

from backend.app.shared.config import get_settings
from backend.app.shared.errors import AppError

TTL_SECONDS = 86400
CLOCK_SKEW_SECONDS = 60
_INVALID_TOKEN_MESSAGE = "Ссылка на место устарела или повреждена. Найдите место заново"


@dataclass(frozen=True, slots=True)
class PoiTokenData:
    osm_id: str
    name: str
    lat: float
    lon: float
    address: str | None
    is_outside_city: bool


def _encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def _resolve_secret(secret: str | None) -> str:
    return secret if secret is not None else get_settings().poi_hmac_secret


def _signature(payload_b64: str, secret: str) -> bytes:
    return hmac.new(
        secret.encode("utf-8"),
        payload_b64.encode("ascii"),
        hashlib.sha256,
    ).digest()


def sign_poi_token(
    payload: Mapping[str, object],
    *,
    secret: str | None = None,
    issued_at: int | None = None,
) -> str:
    data = dict(payload)
    data["iat"] = int(time.time()) if issued_at is None else issued_at
    payload_json = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    payload_b64 = _encode(payload_json.encode("utf-8"))
    signature = _signature(payload_b64, _resolve_secret(secret))
    return f"{payload_b64}.{_encode(signature)}"


def _parse_payload(payload: object, now: int) -> PoiTokenData:
    if not isinstance(payload, dict):
        raise ValueError("payload")
    osm_id = payload.get("osmId")
    name = payload.get("name")
    lat = payload.get("lat")
    lon = payload.get("lon")
    address = payload.get("address")
    is_outside_city = payload.get("isOutsideCity", False)
    iat = payload.get("iat")
    if not isinstance(osm_id, str) or not osm_id:
        raise ValueError("osmId")
    if not isinstance(name, str) or not name:
        raise ValueError("name")
    if isinstance(lat, bool) or not isinstance(lat, (int, float)):
        raise ValueError("lat")
    if isinstance(lon, bool) or not isinstance(lon, (int, float)):
        raise ValueError("lon")
    if address is not None and not isinstance(address, str):
        raise ValueError("address")
    if not isinstance(is_outside_city, bool):
        raise ValueError("isOutsideCity")
    if isinstance(iat, bool) or not isinstance(iat, int):
        raise ValueError("iat")
    if iat > now + CLOCK_SKEW_SECONDS or now - iat > TTL_SECONDS:
        raise ValueError("iat")
    return PoiTokenData(
        osm_id=osm_id,
        name=name,
        lat=float(lat),
        lon=float(lon),
        address=address,
        is_outside_city=is_outside_city,
    )


def verify_poi_token(
    token: str,
    *,
    secret: str | None = None,
    now: int | None = None,
) -> PoiTokenData:
    try:
        payload_b64, signature_b64 = token.split(".", 1)
        expected_signature = _signature(payload_b64, _resolve_secret(secret))
        actual_signature = _decode(signature_b64)
        if not hmac.compare_digest(expected_signature, actual_signature):
            raise ValueError("signature")
        payload = json.loads(_decode(payload_b64))
        return _parse_payload(payload, int(time.time()) if now is None else now)
    except (ValueError, TypeError, binascii.Error, json.JSONDecodeError, UnicodeDecodeError):
        raise AppError(400, "INVALID_POI_TOKEN", _INVALID_TOKEN_MESSAGE) from None
