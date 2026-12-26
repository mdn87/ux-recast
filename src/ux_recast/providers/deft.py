"""Optional metadata lookup in the public Deft directory. Off by default.

Only ``ux-recast toolkit discover --enable --confirm CODE`` imports this module,
and deleting it leaves every local command working. ``search`` performs one
``search_skills`` call for a request the caller already showed and confirmed.

* One fixed HTTPS host and path, with certificate and host name checks. No
  redirect, proxy, cookie, credential, session, retry or alternate host.
* The whole exchange has five seconds and 256 KiB. The byte count covers status
  lines, headers and framing. Compressed replies are refused, so decoded data can
  never exceed what was counted.
* The return value is the unvalidated ``structuredContent.results`` list.
  ``toolkit_maintenance`` keeps the name and link of each valid record. Server
  instructions, text payloads and all other fields are dropped here or there.

The message shapes follow the MCP 2025-06-18 specification and Deft's published
handler. The deployed service has not been called, so live behavior is unverified.
"""
from __future__ import annotations

import http.client
import io
import json
import socket
import ssl
import threading
import time

from ux_recast.toolkit_maintenance import TOPICS, deft_request, parse_json

HOST, PORT, PATH = "usedeft.dev", 443, "/mcp"
SECONDS = 5.0
MAX_BYTES = 256 * 1024
MAX_RESULTS = 5
PROTOCOL = "2025-06-18"


class Unavailable(Exception):
    """The lookup produced nothing usable. ``reason`` is a short stable code."""

    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


class _Budget:
    """One deadline and one byte count shared by every step of the exchange."""

    def __init__(self):
        self.deadline = time.monotonic() + SECONDS
        self.left = MAX_BYTES

    def remaining(self):
        seconds = self.deadline - time.monotonic()
        if seconds <= 0:
            raise Unavailable("timeout")
        return seconds

    def spend(self, count):
        self.left -= count
        if self.left < 0:
            raise Unavailable("too-large")


class _Reader(io.RawIOBase):
    """Feeds ``HTTPResponse`` from the socket while enforcing the budget."""

    def __init__(self, sock, budget):
        self._sock, self._budget = sock, budget

    def readable(self):
        return True

    def readinto(self, buffer):
        self._sock.settimeout(self._budget.remaining())
        count = self._sock.recv_into(buffer)
        self._budget.spend(count)
        return count

    def makefile(self, mode):
        return io.BufferedReader(self)


def _connect(host, port, remaining):
    raw = socket.create_connection((host, port), timeout=remaining())
    try:
        raw.settimeout(remaining())
        return ssl.create_default_context().wrap_socket(raw, server_hostname=host)
    except BaseException:
        raw.close()
        raise


def _read(response, budget):
    if response.length is not None and response.length > budget.left + io.DEFAULT_BUFFER_SIZE:
        raise Unavailable("too-large")
    parts = []
    # Bounded reads: a declared length or chunk size never sizes an allocation.
    while part := response.read(8192):
        parts.append(part)
    if response.length:
        raise Unavailable("truncated")
    return b"".join(parts)


def _exchange(request, connect, budget):
    sock = None

    def post(message, *, first=False):
        nonlocal sock
        if sock is None:
            sock = connect(HOST, PORT, budget.remaining)
        body = json.dumps(message, separators=(",", ":")).encode("utf-8")
        version = "" if first else f"MCP-Protocol-Version: {PROTOCOL}\r\n"
        head = (f"POST {PATH} HTTP/1.1\r\nHost: {HOST}\r\nContent-Type: application/json\r\n"
                "Accept: application/json, text/event-stream\r\nAccept-Encoding: identity\r\n"
                f"{version}Content-Length: {len(body)}\r\n\r\n")
        sock.settimeout(budget.remaining())
        sock.sendall(head.encode("ascii") + body)
        response = http.client.HTTPResponse(_Reader(sock, budget), method="POST")
        try:
            response.begin()
            if 300 <= response.status < 400:
                raise Unavailable("redirect")
            if response.status == 429:
                raise Unavailable("rate-limited")
            if not 200 <= response.status < 300:
                raise Unavailable("http-status")
            if response.getheader("Mcp-Session-Id") is not None:
                raise Unavailable("handshake")
            if response.getheader("Content-Encoding", "identity").strip().lower() != "identity":
                raise Unavailable("encoding")
            payload = _read(response, budget)
            if response.will_close:
                sock.close()
                sock = None
        finally:
            response.close()
        return response, payload

    def call(message, *, first=False):
        response, payload = post(message, first=first)
        if response.status != 200 or response.headers.get_content_type() != "application/json":
            raise Unavailable("malformed")
        try:
            reply = parse_json(payload, "Deft reply")
        except ValueError:
            raise Unavailable("malformed") from None
        if (not isinstance(reply, dict) or reply.get("jsonrpc") != "2.0"
                or type(reply.get("id")) is not int or reply["id"] != message["id"]):
            raise Unavailable("malformed")
        if "error" in reply:
            raise Unavailable("service-error")
        if not isinstance(reply.get("result"), dict):
            raise Unavailable("malformed")
        return reply["result"]

    try:
        hello = call({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": PROTOCOL, "capabilities": {},
            "clientInfo": {"name": "mcp-client", "version": "1"}}}, first=True)
        capabilities = hello.get("capabilities")
        if (hello.get("protocolVersion") != PROTOCOL or not isinstance(capabilities, dict)
                or not isinstance(capabilities.get("tools"), dict)):
            raise Unavailable("handshake")
        response, payload = post({"jsonrpc": "2.0", "method": "notifications/initialized"})
        if response.status not in (202, 204) or payload:
            raise Unavailable("handshake")
        result = call({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
            "name": request["tool"], "arguments": request["arguments"]}})
        if result.get("isError"):
            raise Unavailable("service-error")
        content = result.get("structuredContent")
        records = content.get("results") if isinstance(content, dict) else None
        if (not isinstance(records, list) or len(records) > MAX_RESULTS
                or not all(isinstance(record, dict) for record in records)):
            raise Unavailable("malformed")
        budget.remaining()
        return records
    finally:
        if sock is not None:
            sock.close()


def _reason(error):
    if isinstance(error, Unavailable):
        return error.reason
    if isinstance(error, TimeoutError):
        return "timeout"
    if isinstance(error, (http.client.RemoteDisconnected, http.client.IncompleteRead)):
        return "truncated"
    if isinstance(error, ssl.SSLError):
        return "tls"
    if isinstance(error, OSError):
        return "offline"
    if isinstance(error, (http.client.HTTPException, ValueError)):
        return "malformed"
    return None


def search(request, *, connect=None):
    """Send one confirmed ``request`` and return at most five raw records.

    ``connect(host, port, remaining)`` returns a connected, socket-like object and
    exists so tests can script the peer. Raises ``Unavailable`` for any transport
    or protocol failure and ``ValueError`` for a request outside the reviewed set.
    """
    allowed = [deft_request(topic) for topic in TOPICS]
    if request not in allowed or request["endpoint"] != f"https://{HOST}{PATH}":
        raise ValueError("this request is not in the reviewed Deft vocabulary")
    budget, outcome = _Budget(), {}

    def work():
        try:
            outcome["records"] = _exchange(request, connect or _connect, budget)
        except BaseException as error:  # handed to the calling thread below
            outcome["error"] = error

    # Name resolution has no timeout of its own, so the exchange runs in a daemon
    # thread. Once the deadline passes that thread can no longer send anything.
    worker = threading.Thread(target=work, daemon=True)
    worker.start()
    worker.join(SECONDS)
    if worker.is_alive():
        raise Unavailable("timeout")
    if "error" in outcome:
        reason = _reason(outcome["error"])
        if reason is None:
            raise outcome["error"]
        raise Unavailable(reason) from None
    return outcome["records"]
