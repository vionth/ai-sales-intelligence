from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.analytics.files import MAX_BYTES

# Room for the multipart wrapping around the largest allowed file.
MAX_REQUEST_BYTES = MAX_BYTES + 1024 * 1024


class RequestSizeLimit:
    """Refuse oversized bodies from their headers, before anything is written to disk."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            headers = dict(scope["headers"])
            length = headers.get(b"content-length")
            if length is None and b"transfer-encoding" in headers:
                await JSONResponse({"detail": "Content-Length is required"}, 411)(scope, receive, send)
                return
            if length is not None and int(length) > MAX_REQUEST_BYTES:
                await JSONResponse({"detail": "The request is too large"}, 413)(scope, receive, send)
                return
        await self.app(scope, receive, send)
