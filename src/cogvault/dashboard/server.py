"""Read-only HTTP dashboard server (stdlib only).

Serves /api/* JSON endpoints and /static (or root) HTML/CSS/JS from the
adjacent `static/` directory. Threaded so a slow doctor check can't stall
the auto-refresh fetches.
"""

from __future__ import annotations

import hmac
import ipaddress
import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from cogvault.dashboard import data
from cogvault.dashboard.data import VaultNotFoundError

_STATIC_DIR = Path(__file__).parent / "static"


def is_loopback(host: str) -> bool:
    """Return True if ``host`` binds only to the local loopback interface.

    Uses :func:`ipaddress.ip_address` for a robust check and falls back to
    treating the literal name ``localhost`` as loopback (it isn't a valid IP
    literal so the parse would otherwise raise).
    """
    h = (host or "").strip().strip("[]")
    if h.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(h).is_loopback
    except ValueError:
        # Unknown / non-literal host: be conservative and treat as exposed.
        return False


class Handler(BaseHTTPRequestHandler):
    # Optional bearer token guarding the /api/* endpoints. Set on the server
    # instance by make_server(); None means no auth (loopback binds).
    # Accessed via self.server.auth_token.

    # Silence the default per-request access log: dashboards poll every 3 s
    # and we don't want to spam stdout.
    def log_message(self, format, *args):  # noqa: A002 - stdlib signature
        return

    # ---- helpers -----------------------------------------------------------

    def _security_headers(self) -> None:
        """Emit defensive headers on every response.

        Call after send_response() and before end_headers().
        """
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        # Strict CSP: all assets (incl. the vendored Cytoscape) are same-origin,
        # so script-src 'self' blocks inline + third-party JS. style-src allows
        # 'unsafe-inline' only because the UI sets element.style at runtime.
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            "connect-src 'self'; base-uri 'none'; form-action 'none'; "
            "frame-ancestors 'none'",
        )
        self.send_header("Referrer-Policy", "no-referrer")

    def _json(self, code: int, body) -> None:
        payload = json.dumps(body, default=str).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self._security_headers()
        self.end_headers()
        try:
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _send_404(self, msg: str = "not found") -> None:
        body = msg.encode("utf-8")
        self.send_response(404)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self._security_headers()
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _authorized(self) -> bool:
        """Return True if the request may access /api/* endpoints.

        When the server has no auth_token (loopback bind) every request is
        allowed. Otherwise a matching ``Authorization: Bearer <token>`` header
        is required; comparison is constant-time.
        """
        token = getattr(self.server, "auth_token", None)
        if not token:
            return True
        header = self.headers.get("Authorization", "")
        prefix = "Bearer "
        if not header.startswith(prefix):
            return False
        presented = header[len(prefix) :].strip()
        return hmac.compare_digest(presented, token)

    def _send_401(self) -> None:
        body = b'{"error": "unauthorized"}'
        self.send_response(401)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("WWW-Authenticate", 'Bearer realm="cogvault-dashboard"')
        self._security_headers()
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _static(self, rel: str) -> None:
        # Reject path traversal.
        rel = rel.lstrip("/")
        if not rel:
            rel = "index.html"
        # Resolve and ensure still inside static dir.
        try:
            target = (_STATIC_DIR / rel).resolve()
            target.relative_to(_STATIC_DIR.resolve())
        except (OSError, ValueError):
            self._send_404("invalid path")
            return
        if not target.exists() or not target.is_file():
            self._send_404("static file not found")
            return
        mime, _ = mimetypes.guess_type(str(target))
        try:
            body = target.read_bytes()
        except OSError as exc:
            self._send_404(f"read error: {exc}")
            return
        self.send_response(200)
        self.send_header("Content-Type", mime or "application/octet-stream")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self._security_headers()
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    # ---- routing -----------------------------------------------------------

    def do_GET(self):  # noqa: N802 - stdlib signature
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        qs = parse_qs(parsed.query or "", keep_blank_values=False)

        if path in ("", "/"):
            self._static("index.html")
            return

        if path.startswith("/api/"):
            if not self._authorized():
                self._send_401()
                return
            try:
                self._route_api(path, qs)
            except VaultNotFoundError as exc:
                self._json(404, {"error": "vault not found", "vault": str(exc)})
            except Exception as exc:  # noqa: BLE001 - never crash the loop
                self._json(500, {"error": str(exc)})
            return

        # Fall back to static file serving (supports linked siblings like
        # /dashboard.css and /dashboard.js).
        self._static(path)

    @staticmethod
    def _q1(qs: dict, key: str, default: str | None = None) -> str | None:
        v = qs.get(key)
        if not v:
            return default
        first = v[0]
        return first if first != "" else default

    @staticmethod
    def _qint(qs: dict, key: str, default: int) -> int:
        raw = qs.get(key)
        if not raw:
            return default
        try:
            return int(raw[0])
        except (TypeError, ValueError):
            return default

    def _route_api(self, path: str, qs: dict) -> None:
        if path == "/api/version":
            self._json(200, data.get_version())
            return
        if path == "/api/vaults":
            self._json(200, data.get_vaults())
            return
        if path == "/api/jobs":
            self._json(200, data.get_jobs())
            return
        if path.startswith("/api/jobs/"):
            jid = path[len("/api/jobs/") :]
            jid = jid.strip("/")
            if not jid:
                self._json(400, {"error": "missing job id"})
                return
            j = data.get_job(jid)
            if j is None:
                self._json(404, {"error": "job not found", "id": jid})
            else:
                self._json(200, j)
            return
        if path == "/api/doctor":
            self._json(200, data.get_doctor())
            return

        # /api/vaults/<name>/...
        if path.startswith("/api/vaults/"):
            rest = path[len("/api/vaults/") :]
            # split into ("<name>", "<sub>...") tolerating trailing slashes.
            parts = [p for p in rest.split("/") if p]
            if not parts:
                self._json(400, {"error": "missing vault name"})
                return
            name = parts[0]
            # Bare safety: vault names should not contain path separators.
            if "/" in name or "\\" in name or name in ("..", "."):
                self._json(400, {"error": "invalid vault name"})
                return
            sub = parts[1:]
            if not sub:
                self._json(404, {"error": "no such endpoint", "path": path})
                return
            head = sub[0]
            if head == "entities" and len(sub) == 1:
                kind = self._q1(qs, "kind")
                search = self._q1(qs, "search")
                limit = self._qint(qs, "limit", 200)
                offset = self._qint(qs, "offset", 0)
                self._json(
                    200,
                    data.get_vault_entities(
                        name, kind=kind, search=search, limit=limit, offset=offset
                    ),
                )
                return
            if head == "entities" and len(sub) == 2:
                try:
                    eid = int(sub[1])
                except ValueError:
                    self._json(400, {"error": "invalid entity id"})
                    return
                limit = self._qint(qs, "limit", 20)
                self._json(200, data.get_entity_evidence(name, eid, limit=limit))
                return
            if head == "graph" and len(sub) == 1:
                self._json(200, data.get_vault_graph(name))
                return
            if head == "query" and len(sub) == 1:
                q = self._q1(qs, "q", "")
                mode = self._q1(qs, "mode", "hybrid") or "hybrid"
                k = self._qint(qs, "k", 12)
                self._json(200, data.run_query(name, q or "", mode=mode, k=k))
                return
            self._json(404, {"error": "no such endpoint", "path": path})
            return

        self._json(404, {"error": "no such endpoint", "path": path})


def make_server(host: str, port: int, token: str | None = None) -> ThreadingHTTPServer:
    """Construct a ThreadingHTTPServer ready to serve_forever().

    If ``token`` is set, the /api/* endpoints require an
    ``Authorization: Bearer <token>`` header and respond 401 otherwise.
    Loopback binds typically pass ``token=None`` to preserve the fully-open
    local UX; non-loopback binds should always supply a token.
    """
    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    server.auth_token = token
    return server
