"""Keycloak RS256 JWT validation backed by a cached JWKS.

The user identity is taken exclusively from the validated token's ``sub`` claim.
Client-supplied identity headers (e.g. X-User-ID) are never consulted.
"""

import logging
import threading
import time
from typing import Any, Optional

import httpx
from fastapi import Depends, Header, HTTPException, status
from jose import ExpiredSignatureError, JWTError, jwt

from app.config import settings

logger = logging.getLogger(__name__)

_jwks_lock = threading.Lock()
_jwks_cache: dict[str, dict[str, Any]] = {}
_jwks_fetched_at: float = 0.0


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def _fetch_jwks() -> dict[str, dict[str, Any]]:
    """Download the realm's JWKS and index the signing keys by ``kid``."""
    try:
        response = httpx.get(settings.keycloak_jwks_url, timeout=5.0)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        logger.error("Failed to fetch JWKS from %s: %s", settings.keycloak_jwks_url, exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Identity provider is unavailable",
        ) from exc

    keys = {}
    for key in response.json().get("keys", []):
        if key.get("kid") and key.get("use", "sig") == "sig":
            keys[key["kid"]] = key
    return keys


def _get_signing_key(kid: str) -> dict[str, Any]:
    """Return the JWK for ``kid``; on a miss (e.g. key rotation) bust the cache and refetch once."""
    global _jwks_cache, _jwks_fetched_at

    with _jwks_lock:
        expired = (time.monotonic() - _jwks_fetched_at) > settings.jwks_cache_ttl_seconds
        if expired or not _jwks_cache:
            _jwks_cache = _fetch_jwks()
            _jwks_fetched_at = time.monotonic()

        key = _jwks_cache.get(kid)
        if key is None:
            logger.info("Signing key %s not in JWKS cache, refreshing", kid)
            _jwks_cache = _fetch_jwks()
            _jwks_fetched_at = time.monotonic()
            key = _jwks_cache.get(kid)

    if key is None:
        raise _unauthorized("Unknown token signing key")
    return key


def validate_token(token: str) -> dict[str, Any]:
    try:
        header = jwt.get_unverified_header(token)
    except JWTError as exc:
        raise _unauthorized("Malformed token") from exc

    if header.get("alg") != "RS256":
        raise _unauthorized("Unsupported token algorithm")
    kid = header.get("kid")
    if not kid:
        raise _unauthorized("Token has no key id")

    key = _get_signing_key(kid)
    try:
        claims = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            audience=settings.keycloak_audience,
            issuer=settings.keycloak_issuer,
            options={"verify_at_hash": False},
        )
    except ExpiredSignatureError as exc:
        raise _unauthorized("Token has expired") from exc
    except JWTError as exc:
        raise _unauthorized(f"Invalid token: {exc}") from exc

    if not claims.get("sub"):
        raise _unauthorized("Token has no subject")
    return claims


def get_current_user(authorization: Optional[str] = Header(default=None)) -> dict[str, Any]:
    if not authorization:
        raise _unauthorized("Missing Authorization header")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise _unauthorized("Authorization header must be a Bearer token")
    return validate_token(token.strip())


def get_current_user_id(claims: dict[str, Any] = Depends(get_current_user)) -> str:
    return claims["sub"]


def require_admin(claims: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    """Allow only users holding the configured Keycloak realm role (default: ``admin``)."""
    roles = claims.get("realm_access", {}).get("roles", [])
    if settings.admin_role not in roles:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator role required")
    return claims
