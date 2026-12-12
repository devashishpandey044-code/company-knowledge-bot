"""The refresh token as an httpOnly cookie, so browser JavaScript can never read it.

- httpOnly: scripts (including injected ones, XSS) can't read it
- SameSite=Strict: the browser never sends it with requests started by other websites (CSRF)
- Path=/api/v1/auth: it is only sent to the auth endpoints, not to every request
- Secure (outside local development): only sent over HTTPS
"""

from fastapi import Response

from app.core.config import get_settings

REFRESH_COOKIE = "kb_refresh"
COOKIE_PATH = "/api/v1/auth"


def set_refresh_cookie(response: Response, refresh_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=refresh_token,
        max_age=settings.refresh_token_days * 24 * 60 * 60,
        path=COOKIE_PATH,
        httponly=True,
        samesite="strict",
        secure=settings.environment not in {"local", "test"},
    )


def clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(key=REFRESH_COOKIE, path=COOKIE_PATH)
