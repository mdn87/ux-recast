"""Local gaps, offline leads and the opt-in Deft lookup, over a scripted socket.

No test opens a connection. The scripted reply follows the structured result read
in Deft's handler at ``b0e97f2``; the deployed service was never called.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
import os
import socket
import ssl
import subprocess
import sys
import threading
import time

import pytest

from ux_recast import toolkit_maintenance as maintenance
from ux_recast.providers import deft

NOW = datetime(2026, 12, 26, 17, 0, tzinfo=timezone.utc)
CATALOG = {
    "schema": "ux-recast/scenarios@1", "revision": "1",
    "sources": [{
        "key": "focus-flow", "destination": "return-to-record", "revision": "d" * 40,
        "url": f"https://github.com/batuhankarasakal/Skills/blob/{'d' * 40}/skills/focus-flow/SKILL.md",
        "path": "skills/focus-flow/SKILL.md", "blob": "a" * 40, "sha256": "b" * 64, "bytes": 10,
        "license": "MIT", "attribution": "Batuhan Karasakal", "readme": True}],
    "entries": [{"id": "return-to-record", "title": "Return to a record", "kind": "comparison",
                 "task": "Return to the same row.", "baseline": "Restore by key."}],
}


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("a test tried to reach the network")
    for name in ("create_connection", "getaddrinfo"):
        monkeypatch.setattr(socket, name, refuse)


def parse(*argv):
    parser = argparse.ArgumentParser()
    maintenance.add_commands(parser.add_subparsers(dest="command", required=True))
    return parser.parse_args([str(a) for a in argv])


def run(*argv, **kwargs):
    kwargs.setdefault("now", NOW)
    return maintenance.run(parse(*argv), CATALOG, **kwargs)


def http(body=b"", status="200 OK", **headers):
    raw = body if isinstance(body, bytes) else json.dumps(body).encode()
    fields = {"Content-Type": "application/json", "Content-Length": len(raw)}
    fields.update({k.replace("_", "-"): v for k, v in headers.items()})
    head = "".join(f"{k}: {v}\r\n" for k, v in fields.items() if v is not None)
    return f"HTTP/1.1 {status}\r\n{head}\r\n".encode() + raw


HELLO = {"jsonrpc": "2.0", "id": 1, "result": {
    "protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "deft"},
    "instructions": "INJECTED-DIRECTION"}}
READY = http(status="202 Accepted")


def lead(name="list-focus", slug="acme/list-focus", **extra):
    return {"name": name, "url": f"https://usedeft.dev/skills/{slug}", **extra}


def reply(*items, **extra):
    return {"jsonrpc": "2.0", "id": 2, "result": {
        "content": [{"type": "text", "text": "DUPLICATE-TEXT"}], "structuredContent": {"results": list(items)}, **extra}}


class Wire:
    """A connected socket that answers one scripted response per request."""

    def __init__(self, *responses, step=None, delay=0):
        self.responses, self.step, self.delay = list(responses), step, delay
        self.sent, self.pending, self.opened, self.closed = [], b"", [], 0

    def connect(self, host, port, remaining):
        assert 0 < remaining() <= deft.SECONDS
        self.opened.append((host, port))
        return self

    def settimeout(self, seconds):
        assert seconds > 0

    def sendall(self, data):
        self.sent.append(bytes(data))
        self.pending = self.responses.pop(0) if self.responses else b""

    def recv_into(self, buffer):
        time.sleep(self.delay)
        part = self.pending[:min(len(buffer), self.step or len(buffer))]
        buffer[:len(part)] = part
        self.pending = self.pending[len(part):]
        return len(part)

    def close(self):
        self.closed += 1


def discover(*argv, wire=None, **kwargs):
    kwargs.setdefault("connect", wire.connect if wire else None)
    return run("discover", "--provider", "deft", "--topic", "list-return", *argv, **kwargs)


def send(*responses, argv=(), wire=None, **kwargs):
    wire = wire or Wire(*responses)
    code = discover()["confirmation"]
    return discover("--enable", "--confirm", code, *argv, wire=wire, **kwargs), wire


def answered(*items, **extra):
    return http(HELLO), READY, http(reply(*items, **extra))


def test_gap_previews_then_saves_only_the_public_topic_and_local_notes(tmp_path):
    out = tmp_path / "gap.json"
    notes = "PRIVATE-MARKER row is lost"
    preview = run("gap", "--topic", "list-return", "--notes", notes)
    assert preview["status"] == "preview" and notes not in json.dumps(preview)
    assert list(tmp_path.iterdir()) == []
    saved = run("gap", "--topic", "list-return", "--surface", "tui", "--notes", notes, "--out", out)
    assert saved["status"] == "ok" and saved["catalog_revision"] == "1" and saved["warnings"] == []
    assert json.loads(out.read_text("utf-8")) == {
        "schema": "ux-recast/gap@1", "topic": "list-return", "surface": "tui",
        "catalog_revision": "1", "notes": notes}
    before = out.read_bytes()
    with pytest.raises(FileExistsError):
        run("gap", "--topic", "list-return", "--out", out)
    assert out.read_bytes() == before
    # A saved gap never feeds the lookup.
    assert notes not in json.dumps(discover())


@pytest.mark.parametrize("argv", [
    ["gap", "--topic", "my secret project"], ["gap"],
    ["discover", "--provider", "other", "--topic", "list-return"],
    ["discover", "--provider", "deft", "--topic", "free text"],
    ["discover", "--provider", "deft", "--topic", "other"]])
def test_topics_and_providers_come_from_the_reviewed_list(argv, capsys):
    with pytest.raises(SystemExit) as stopped:
        parse(*argv)
    assert stopped.value.code == 2


def test_bad_notes_catalog_and_destinations_are_refused(tmp_path):
    for notes in ("x" * 5000, "bad\x1b[2J"):
        with pytest.raises(ValueError):
            run("gap", "--topic", "list-return", "--notes", notes, "--out", tmp_path / "g.json")
    with pytest.raises(ValueError):
        maintenance.run(parse("gap", "--topic", "list-return"), {"schema": "other", "revision": "1"})
    with pytest.raises(OSError):
        run("gap", "--topic", "list-return", "--out", tmp_path / "absent" / "g.json")
    with pytest.raises(ValueError):
        run("gap", "--topic", "list-return", "--out", os.path.join(os.path.dirname(maintenance.__file__), "g.json"))
    assert list(tmp_path.iterdir()) == []


def test_partial_write_is_removed(tmp_path, monkeypatch):
    def full(descriptor):
        raise OSError("disk full")
    monkeypatch.setattr(maintenance.os, "fsync", full)
    with pytest.raises(OSError):
        run("gap", "--topic", "list-return", "--out", tmp_path / "gap.json")
    assert list(tmp_path.iterdir()) == []


def leads_file(tmp_path, *leads, **extra):
    path = tmp_path / "leads.json"
    path.write_text(json.dumps({"schema": "ux-recast/leads@1", "leads": list(leads), **extra}), encoding="utf-8")
    return path


def saved_lead(retrieved="2026-12-20T10:00:00Z", **extra):
    return {**lead(), "query": "keyboard focus list", "retrieved": retrieved, **extra}


def test_import_labels_leads_unreviewed_and_reports_freshness_and_duplicates(tmp_path):
    source = leads_file(
        tmp_path, saved_lead(install="npx run-me", description="IGNORED-PROSE"), saved_lead(),
        saved_lead("2026-01-01T00:00:00Z", **lead("old", "acme/old")),
        saved_lead(None, **lead("undated", "acme/undated")),
        saved_lead("2027-01-01T00:00:00Z", **lead("future", "acme/future")),
        saved_lead(source_changed=True, **lead("moved", "acme/moved")),
        saved_lead(**lead("focus-flow", "batuhankarasakal/focus-flow")))
    out = tmp_path / "unreviewed.json"
    snapshot = json.dumps(CATALOG)
    result = run("import-leads", "--in", source, "--out", out)
    assert result["review"] == "unreviewed" and result["dropped"]["duplicate"] == 1
    by_name = {x["name"]: x for x in result["leads"]}
    assert {n: x["freshness"] for n, x in by_name.items()} == {
        "list-focus": "current", "old": "stale", "undated": "unknown", "future": "unknown",
        "moved": "changed", "focus-flow": "current"}
    assert [n for n, x in by_name.items() if not x["needs_fresh_check"]] == ["list-focus", "focus-flow"]
    assert by_name["focus-flow"]["duplicate_of"] == "focus-flow" and by_name["old"]["duplicate_of"] is None
    text = out.read_text("utf-8")
    assert "run-me" not in text and "IGNORED-PROSE" not in text and "run-me" not in json.dumps(result)
    assert json.loads(text)["review"] == "unreviewed"
    assert json.dumps(CATALOG) == snapshot
    # What was saved can be imported again, and it keeps its flags.
    again = run("import-leads", "--in", out)
    assert again["status"] == "preview" and again["leads"] == result["leads"]


def test_same_link_with_a_different_name_needs_a_fresh_check(tmp_path):
    result = run("import-leads", "--in", leads_file(tmp_path, saved_lead(), saved_lead(name="renamed")))
    assert [x["freshness"] for x in result["leads"]] == ["changed"]


@pytest.mark.parametrize("change", [
    {"url": "https://usedeft.dev/skills/a/b?q=1"}, {"url": "https://usedeft.dev.evil.test/skills/a/b"},
    {"name": "<b>x</b>"}, {"name": 4}, {"query": "my private project"}, {"query": None},
    {"retrieved": "yesterday"}, {"retrieved": "2026-13-40T00:00:00Z"}, {"source_changed": "no"}])
def test_import_rejects_an_invalid_lead_without_writing(tmp_path, change):
    out = tmp_path / "out.json"
    with pytest.raises(ValueError):
        run("import-leads", "--in", leads_file(tmp_path, saved_lead(**change)), "--out", out)
    assert not out.exists()


@pytest.mark.parametrize("raw", [
    b"", b"[]", b"\xff", b'{"schema":"other","leads":[]}', b'{"schema":"ux-recast/leads@1"}',
    b'{"schema":"ux-recast/leads@1","leads":[],"leads":[]}', b'{"schema":"ux-recast/leads@1","leads":[4]}',
    b"[" * 200000, b'{"a":NaN}', b" " * 300000], ids=range(10))
def test_import_rejects_malformed_or_oversized_files(tmp_path, raw):
    path = tmp_path / "bad.json"
    path.write_bytes(raw)
    with pytest.raises(ValueError):
        run("import-leads", "--in", path)


def test_import_caps_the_number_of_leads(tmp_path):
    many = [saved_lead(**lead(f"n{i}", f"acme/n{i}")) for i in range(51)]
    with pytest.raises(ValueError):
        run("import-leads", "--in", leads_file(tmp_path, *many))


def test_preview_shows_the_exact_request_and_stays_offline():
    result = discover(wire=(wire := Wire()))
    assert result["status"] == "preview" and result["reason"] == "not-enabled" and wire.opened == []
    assert result["request"]["endpoint"] == "https://usedeft.dev/mcp"
    assert result["request"]["tool"] == "search_skills"
    assert result["request"]["arguments"] == {"query": "keyboard focus list", "limit": 5}
    assert "connection" in result["disclosure"]
    assert [x["id"] for x in result["local"]] == ["return-to-record"] and result["leads"] == []


def test_missing_denied_changed_or_expired_confirmation_sends_nothing(tmp_path, monkeypatch):
    code = discover()["confirmation"]
    other = run("discover", "--provider", "deft", "--topic", "data-table")["confirmation"]
    for argv, reason, now in (
        (["--enable"], "confirmation-required", NOW), (["--confirm", code], "not-enabled", NOW),
        (["--enable", "--confirm", "no"], "confirmation-mismatch", NOW),
        (["--enable", "--confirm", "٣-" + "a" * 16], "confirmation-mismatch", NOW),
        (["--enable", "--confirm", other], "confirmation-mismatch", NOW),
        (["--enable", "--confirm", code], "confirmation-expired", NOW + timedelta(minutes=6)),
        (["--enable", "--confirm", code], "confirmation-expired", NOW - timedelta(minutes=1)),
    ):
        wire = Wire()
        result = discover(*argv, "--out", tmp_path / "x.json", wire=wire, now=now)
        assert (result["status"], result["reason"]) == ("preview", reason) and wire.opened == []
    monkeypatch.setattr(maintenance, "ENDPOINT", "https://elsewhere.test/mcp")
    wire = Wire()
    assert discover("--enable", "--confirm", code, wire=wire)["reason"] == "confirmation-mismatch"
    assert wire.opened == [] and list(tmp_path.iterdir()) == []


def test_adapter_refuses_any_request_it_was_not_built_for():
    good = discover()["request"]
    for change in ({"endpoint": "https://usedeft.dev.evil.test/mcp"}, {"tool": "get_skill"},
                   {"arguments": {"query": "keyboard focus list", "limit": 25}},
                   {"arguments": {"query": "my private project", "limit": 5}}):
        wire = Wire()
        with pytest.raises(ValueError):
            deft.search({**good, **change}, connect=wire.connect)
        assert wire.opened == []


def test_confirmed_search_sends_exact_bytes_and_returns_inert_leads(tmp_path):
    out = tmp_path / "leads.json"
    result, wire = send(*answered(lead(description="IGNORED-PROSE", install="npx run-me", stars=9)), argv=["--out", out])
    assert result["status"] == "ok" and result["review"] == "unreviewed"
    assert wire.opened == [("usedeft.dev", 443)] and wire.closed == 1
    messages = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {},
            "clientInfo": {"name": "mcp-client", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
            "name": "search_skills", "arguments": {"query": "keyboard focus list", "limit": 5}}}]
    expected = []
    for index, message in enumerate(messages):
        body = json.dumps(message, separators=(",", ":")).encode()
        version = "MCP-Protocol-Version: 2025-06-18\r\n" if index else ""
        expected.append((
            "POST /mcp HTTP/1.1\r\nHost: usedeft.dev\r\nContent-Type: application/json\r\n"
            "Accept: application/json, text/event-stream\r\nAccept-Encoding: identity\r\n"
            f"{version}Content-Length: {len(body)}\r\n\r\n").encode() + body)
    assert wire.sent == expected
    assert result["leads"] == [{
        "name": "list-focus", "url": "https://usedeft.dev/skills/acme/list-focus", "query": "keyboard focus list",
        "retrieved": "2026-12-26T17:00:00Z", "source": "deft", "freshness": "current",
        "needs_fresh_check": False, "duplicate_of": None}]
    saved = json.loads(out.read_text("utf-8"))
    assert set(saved["leads"][0]) == {"name", "url", "query", "retrieved"}
    for marker in ("INJECTED", "DUPLICATE-TEXT", "IGNORED-PROSE", "run-me"):
        assert marker not in json.dumps(result) and marker not in out.read_text("utf-8")
    assert [x["id"] for x in result["local"]] == ["return-to-record"]


def test_nothing_is_saved_without_out_and_an_existing_file_stops_before_sending(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result, _ = send(*answered(lead()))
    assert result["leads"] and result["saved"] is None and list(tmp_path.iterdir()) == []
    taken = tmp_path / "mine.json"
    taken.write_text("mine")
    wire = Wire(*answered(lead()))
    with pytest.raises(FileExistsError):
        send(wire=wire, argv=["--out", taken])
    assert wire.opened == [] and taken.read_text() == "mine"


def test_plausible_unrelated_leads_stay_separate_from_local_matches():
    result, _ = send(*answered(lead("agent-skill", "prlens/agent-skill")))
    assert [x["id"] for x in result["local"]] == ["return-to-record"]
    assert [x["name"] for x in result["leads"]] == ["agent-skill"] and "score" not in json.dumps(result)


@pytest.mark.parametrize("bad", [
    lead(name="<img src=x>"), lead(name="[x](y)"), lead(name="a\u202eb"), lead(name="a\nb"), lead(name="\ud800"),
    lead(name="x" * 65), lead(name=""), lead(name=None), lead(name="`rm`"),
    *({"name": "ok", "url": url} for url in (
        None, "http://usedeft.dev/skills/a/b", "https://user:pw@usedeft.dev/skills/a/b",
        "https://usedeft.dev:443/skills/a/b", "https://usedeft.dev/skills/a/b?x=1", "https://usedeft.dev/skills/a/b#x",
        "https://usedeft.dev/skills/../a", "https://usedeft.dev/skills/a/%2e%2e", "https://usedeft.dev/skills/a//b",
        "https://usedeft.dev/skills/a/b/", "https://usedeft.dev/skills/a", "https://usedeft.dev/docs/mcp",
        "https://USEDEFT.dev/skills/a/b", "https://usedeft.dev.evil.test/skills/a/b", "https://evil.test/skills/a/b",
        "https://usedeft.dev/skills/a\\b", "https://usedeft.dev/skills/a/b\n", "javascript:alert(1)"))])
def test_hostile_records_are_dropped_and_counted(bad):
    result, _ = send(*answered(bad, lead()))
    assert [x["name"] for x in result["leads"]] == ["list-focus"] and result["dropped"]["invalid"] == 1


def test_duplicates_known_sources_and_the_text_budget():
    result, _ = send(*answered(lead(), lead(slug="Acme/List-Focus"), lead("focus-flow", "batuhankarasakal/focus-flow")))
    assert [x["duplicate_of"] for x in result["leads"]] == [None, "focus-flow"] and result["dropped"]["duplicate"] == 1
    long = [lead("n" * 60, f"acme/{'s' * 100}{i}") for i in range(5)]
    result, _ = send(*answered(*long))
    fields = ("name", "url", "query", "retrieved")
    size = sum(len(x[f].encode()) for x in result["leads"] for f in fields)
    assert 0 < size <= 800 and result["dropped"]["over_budget"] == 5 - len(result["leads"]) > 0


def test_empty_result_is_an_answer(tmp_path):
    result, _ = send(*answered(), argv=["--out", tmp_path / "x.json"])
    assert result["status"] == "ok" and result["reason"] == "no-leads" and result["saved"] is None
    assert list(tmp_path.iterdir()) == []


def changed(message, **fields):
    return {**message, **fields}


BIG = b" " * (256 * 1024)
FAILURES = {
    "wrong id": ([*answered()[:2], http(changed(reply(), id=3))], "malformed"),
    "boolean id": ([http(changed(HELLO, id=True))], "malformed"),
    "no version tag": ([http(changed(HELLO, jsonrpc="1.0"))], "malformed"),
    "not json": ([http(b"<html>")], "malformed"),
    "bad utf-8": ([http(b"\xff")], "malformed"),
    "deep json": ([http(b"[" * 100000)], "malformed"),
    "duplicate keys": ([http(b'{"id":1,"id":1}')], "malformed"),
    "html type": ([http(HELLO, Content_Type="text/html")], "malformed"),
    "event stream": ([http(HELLO, Content_Type="text/event-stream")], "malformed"),
    "not http": ([b"hello\r\n\r\n"], "malformed"),
    "old protocol": ([http(changed(HELLO, result={**HELLO["result"], "protocolVersion": "2024-11-05"}))], "handshake"),
    "no tools": ([http(changed(HELLO, result={**HELLO["result"], "capabilities": {}}))], "handshake"),
    "session": ([http(HELLO, Mcp_Session_Id="abc")], "handshake"),
    "notification answered": ([http(HELLO), http(HELLO)], "handshake"),
    "rpc error": ([http({"jsonrpc": "2.0", "id": 1, "error": {"code": 1, "message": "INJECTED"}})], "service-error"),
    "tool error": (answered(isError=True), "service-error"),
    "no structure": ([*answered()[:2], http(reply(structuredContent=None))], "malformed"),
    "results not a list": ([*answered()[:2], http(reply(structuredContent={"results": {}}))], "malformed"),
    "record not an object": (answered("x"), "malformed"),
    "six results": (answered(*(lead(str(i), f"a/{i}") for i in range(6))), "malformed"),
    "redirect": ([http(status="302 Found", Location="https://evil.test/")], "redirect"),
    "rate limited": ([http(status="429 Too Many Requests", Retry_After="1")], "rate-limited"),
    "server error": ([http(status="503 Unavailable")], "http-status"),
    "compressed": ([http(HELLO, Content_Encoding="gzip")], "encoding"),
    "truncated body": ([http(HELLO, Content_Length=9999)], "truncated"),
    "truncated chunk": ([http(b"ff\r\n{", Content_Length=None, Transfer_Encoding="chunked")], "truncated"),
    "empty reply": ([b""], "truncated"),
    "huge length": ([http(HELLO, Content_Length=10 ** 15)], "too-large"),
    "huge chunk": ([http(b"ffffffffff\r\n" + BIG, Content_Length=None, Transfer_Encoding="chunked")], "too-large"),
    "large body": ([http(BIG)], "too-large"),
    "large headers": ([http(HELLO, **{f"X{i}": "y" * 60000 for i in range(6)})], "too-large"),
    "cumulative": ([http(json.dumps(HELLO).encode() + BIG[:200000]), READY,
                    http(json.dumps(reply()).encode() + BIG[:100000])], "too-large"),
}


@pytest.mark.parametrize("name", FAILURES)
def test_failures_are_explicit_never_retried_and_keep_local_results(name, tmp_path):
    responses, reason = FAILURES[name]
    result, wire = send(*responses, argv=["--out", tmp_path / "x.json"])
    assert (result["status"], result["reason"]) == ("unavailable", reason)
    assert result["leads"] == [] and [x["id"] for x in result["local"]] == ["return-to-record"]
    assert len(wire.sent) == len(responses) and len(wire.opened) == 1 and wire.closed == 1
    assert "INJECTED" not in json.dumps(result) and list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("error, reason", [
    (socket.gaierror("no name"), "offline"), (ConnectionRefusedError(), "offline"), (TimeoutError(), "timeout"),
    (ssl.SSLCertVerificationError("bad"), "tls")])
def test_connection_failures(error, reason):
    calls = []

    def connect(*args):
        calls.append(args)
        raise error
    result, _ = send(connect=connect)
    assert (result["status"], result["reason"]) == ("unavailable", reason) and len(calls) == 1


def test_a_closed_connection_is_reopened_to_the_same_host_only():
    result, wire = send(http(HELLO, Connection="close"), http(status="202 Accepted", Connection="close"),
                        http(reply(lead()), Connection="close"))
    assert result["leads"] and wire.opened == [("usedeft.dev", 443)] * 3 and wire.closed == 3 and len(wire.sent) == 3


def test_chunked_replies_are_read():
    raw = json.dumps(reply(lead())).encode()
    body = b"%x\r\n%s\r\n0\r\n\r\n" % (len(raw), raw)
    result, _ = send(http(HELLO), READY, http(body, Content_Length=None, Transfer_Encoding="chunked"))
    assert len(result["leads"]) == 1


def test_the_whole_operation_is_bounded_in_time(monkeypatch):
    monkeypatch.setattr(deft, "SECONDS", 0.3)
    release = threading.Event()
    late = Wire(*answered(lead()))

    def stuck(*args):
        release.wait(10)
        return late

    for kwargs in ({"connect": stuck}, {"wire": Wire(*answered(lead()), step=1, delay=0.02)}):
        started = time.monotonic()
        result, _ = send(**kwargs)
        assert (result["status"], result["reason"]) == ("unavailable", "timeout")
        assert time.monotonic() - started < 2
    release.set()
    for _ in range(100):
        if late.closed:
            break
        time.sleep(0.02)
    # A connection that arrives after the deadline is closed unused.
    assert late.closed == 1 and late.sent == []


def test_default_connection_verifies_the_host(monkeypatch):
    seen = {}

    class Raw:
        def settimeout(self, value):
            seen["timeout"] = value

        def close(self):
            seen["closed"] = True

    def wrap(self, raw, server_hostname=None, **kwargs):
        seen.update(host=server_hostname, check=self.check_hostname, mode=self.verify_mode)
        raise ssl.SSLCertVerificationError("bad")
    monkeypatch.setattr(socket, "create_connection", lambda address, timeout: seen.update(address=address) or Raw())
    monkeypatch.setattr(ssl.SSLContext, "wrap_socket", wrap)
    code = discover()["confirmation"]
    result = discover("--enable", "--confirm", code)
    assert result["reason"] == "tls" and seen["closed"]
    assert seen["address"] == ("usedeft.dev", 443) and seen["host"] == "usedeft.dev"
    assert seen["check"] is True and seen["mode"] == ssl.CERT_REQUIRED


def test_everything_local_works_with_the_adapter_absent(tmp_path, monkeypatch):
    code = discover()["confirmation"]
    monkeypatch.setitem(sys.modules, "ux_recast.providers.deft", None)
    monkeypatch.delattr("ux_recast.providers.deft", raising=False)
    result = discover("--enable", "--confirm", code)
    assert (result["status"], result["reason"]) == ("preview", "adapter-missing") and result["local"]
    assert discover()["status"] == "preview"
    assert run("gap", "--topic", "list-return", "--out", tmp_path / "gap.json")["status"] == "ok"
    assert run("import-leads", "--in", leads_file(tmp_path, saved_lead()))["leads"]


def test_default_paths_load_neither_the_adapter_nor_network_modules():
    script = (
        "import sys, argparse\nfrom ux_recast import toolkit_maintenance as m\n"
        "p = argparse.ArgumentParser(); m.add_commands(p.add_subparsers(dest='command'))\n"
        "c = {'schema': 'ux-recast/scenarios@1', 'revision': '1', 'sources': [], 'entries': []}\n"
        "m.run(p.parse_args(['discover', '--provider', 'deft', '--topic', 'list-return']), c)\n"
        "m.run(p.parse_args(['gap', '--topic', 'list-return']), c)\n"
        "print([n for n in ('ux_recast.providers.deft', 'ssl', 'socket', 'http.client') if n in sys.modules])")
    result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=30)
    assert result.stdout.strip() == "[]", result.stderr
