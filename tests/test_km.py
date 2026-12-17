import asyncio
import json
import os
import subprocess
import sys
from base64 import b64decode
from io import BytesIO

import httpx2
import keyring
import pytest
from keyring.backend import KeyringBackend
from mcp import Client

from km_gsic_mcp import settings
from km_gsic_mcp.api import KmApi
from km_gsic_mcp.server import create_server

TOKEN = "kmgsic_" + "a" * 43
ITEM = {
    "id": "7QX2AB", "title": "คู่มือนำเข้าชุดข้อมูล", "type": "sop", "type_label": "คู่มือปฏิบัติงาน (SOP)",
    "category": {"slug": "data-catalog", "name": "บัญชีข้อมูล"}, "unit": None, "summary": "สรุป",
    "updated_at": "2026-12-01T00:00:00.000Z", "review_status": "review_due", "url": "http://localhost:3100/k/7QX2AB",
}
DOC = {**ITEM, "version": "v", "published_at": None, "review_due": None, "datasets": [{"title": "ชุด", "ref": "r"}], "part": 1, "parts": 2, "markdown": "## หัวข้อ\n\nเนื้อหาไทย", "next_cursor": "abc"}


class Memory(KeyringBackend):
    priority = 1

    def __init__(self):
        self.d = {}

    def get_password(self, s, u):
        return self.d.get((s, u))

    def set_password(self, s, u, p):
        self.d[s, u] = p

    def delete_password(self, s, u):
        if self.d.pop((s, u), None) is None:
            raise keyring.errors.PasswordDeleteError


@pytest.fixture(autouse=True)
def vault(monkeypatch):
    monkeypatch.delenv("KM_BASE_URL", raising=False)
    old = keyring.get_keyring()
    keyring.set_keyring(Memory())
    settings.save_token(TOKEN)
    yield
    keyring.set_keyring(old)


def call(handler, tool, args):
    async def go():
        async with Client(create_server(KmApi(httpx2.MockTransport(handler)))) as c:
            return await c.call_tool(tool, args)

    return asyncio.run(go())


def ok(body):
    return lambda req: httpx2.Response(200, json=body)


DRAFT = {"id": "7QX2AB", "title": "ร่าง", "stage": "draft", "type": "howto", "summary": "ส", "access_level": "ภายในศูนย์ฯ", "updated_at": "x", "version": "v1", "sources": [{"ref": "GDC-2026-000050", "label": "GDC-2026-000050"}], "edit_url": "http://localhost:3100/admin"}


def test_add_draft_image(tmp_path, monkeypatch):
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    monkeypatch.setenv("KM_DOC_DIRS", str(allowed))
    local = allowed / "figure.png"
    local.write_bytes(b"image")
    outside = tmp_path / "figure.png"
    outside.write_bytes(b"image")
    args = {"id": "7QX2AB", "version": "v1", "path": str(local), "alt": "แผนภาพ", "caption": "ภาพที่ 1"}
    seen = []

    def handler(req):
        seen.append((req.method, req.url.path, json.loads(req.content)))
        return httpx2.Response(200, json=DRAFT | {
            "version": "v2", "image": {"id": 5, "alt": args["alt"], "caption": args["caption"], "filename": "figure.webp"},
            "preview_url": "http://localhost:3100/preview/1",
        })

    result = call(handler, "km_add_draft_image", args)
    assert not result.is_error
    assert result.structured_content["version"] == "v2"
    assert result.structured_content["image"]["id"] == 5
    assert call(handler, "km_add_draft_image", args | {"path": str(outside)}).is_error
    assert seen == [("POST", "/api/km/v1/drafts/7QX2AB/images", {
        "version": "v1", "alt": args["alt"], "caption": args["caption"], "image": "aW1hZ2U=",
    })]


def test_list_and_embed_pdf_image(tmp_path, monkeypatch):
    from PIL import Image
    from pypdf import PdfReader, PdfWriter

    monkeypatch.setenv("KM_DOC_DIRS", str(tmp_path))
    writer = PdfWriter()
    writer.add_blank_page(100, 100)
    target = writer.add_blank_page(100, 100)
    for size, color in [((16, 10), "red"), ((20, 12), "blue")]:
        buffer = BytesIO()
        Image.new("RGB", size, color).save(buffer, "PDF")
        buffer.seek(0)
        target.merge_page(PdfReader(buffer).pages[0])
    buffer.seek(0)
    writer.add_page(PdfReader(buffer).pages[0])
    path = tmp_path / "figures.pdf"
    writer.write(path)
    source = {"path": str(path), "page": 2}
    args = {**source, "id": "7QX2AB", "version": "v1", "alt": "ภาพที่เลือก"}
    sent = []

    def handler(req):
        sent.append(json.loads(req.content))
        return httpx2.Response(200, json=DRAFT | {
            "version": "v2", "image": {"id": 6, "alt": args["alt"], "caption": "", "filename": "selected.webp"},
            "preview_url": "http://localhost:3100/preview/1",
        })

    empty = call(handler, "km_list_pdf_images", source | {"page": 1})
    assert empty.structured_content["images"] == []
    listed = call(handler, "km_list_pdf_images", source)
    assert not listed.is_error
    assert [(x["index"], x["width"], x["height"]) for x in listed.structured_content["images"]] == [(1, 16, 10), (2, 20, 12)]
    for invalid in [args, args | {"page": None}, args | {"page": 1}, args | {"page": 4}, args | {"image_index": 3}]:
        assert call(handler, "km_add_draft_image", invalid).is_error
    assert sent == []
    inserted = call(handler, "km_add_draft_image", args | {"image_index": 2})
    assert not inserted.is_error and inserted.structured_content["image"]["id"] == 6
    assert len(sent) == 1 and set(sent[0]) == {"version", "alt", "caption", "image"}
    with Image.open(BytesIO(b64decode(sent[0]["image"]))) as image:
        assert image.size == (20, 12)
        red, green, blue = image.getpixel((0, 0))
        assert blue > 200 and red < 20 and green < 20

    combined = []

    def batch_handler(req):
        body = json.loads(req.content)
        combined.append(body)
        images = [{"id": i, "alt": x["alt"], "caption": "", "filename": f"{i}.webp"} for i, x in enumerate(body["images"], start=6)]
        return httpx2.Response(200, json=DRAFT | {"version": "v3", "images": images, "preview_url": "http://localhost:3100/preview/1"})

    batch = {"path": str(path), "id": "7QX2AB", "version": "v2"}
    selections = [{"page": 3, "alt": "ภาพสีน้ำเงิน"}, {"page": 2, "image_index": 1, "alt": "ภาพสีแดง"}]
    bad = [selections[0], selections[1] | {"image_index": 4}]
    assert call(batch_handler, "km_add_draft_pdf_images", batch | {"selections": bad}).is_error
    assert call(batch_handler, "km_add_draft_pdf_images", batch | {"selections": [selections[0]] * 2}).is_error
    inserted = call(batch_handler, "km_add_draft_pdf_images", batch | {"selections": selections})
    assert not inserted.is_error
    assert [(img["page"], img["image_index"]) for img in inserted.structured_content["images"]] == [(3, 1), (2, 1)]
    assert len(combined) == 1 and combined[0]["version"] == "v2"
    assert [Image.open(BytesIO(b64decode(x["image"]))).size for x in combined[0]["images"]] == [(20, 12), (16, 10)]


def test_replace_text():
    seen = []

    def h(req):
        seen.append((req.method, req.url.path, json.loads(req.content)))
        return httpx2.Response(200, json=DRAFT | {"counts": [2]})

    reps = [{"find": "เดิม", "replace": "ใหม่"}]
    assert "แทนแล้ว 2 แห่ง" in call(h, "km_replace_text", {"id": "7QX2AB", "version": "v1", "replacements": reps}).content[0].text
    assert seen == [("POST", "/api/km/v1/drafts/7QX2AB/replace", {"version": "v1", "replacements": reps})]


def test_create_and_append():
    seen = []

    def h(req):
        seen.append((req.method, req.url.path, json.loads(req.content)))
        return httpx2.Response(200, json=DRAFT)

    src = [{"ref": "GDC-2026-000050"}, {"ref": "sha256:" + "a" * 64, "label": "ก.docx"}]
    new = {"title": "ชื่อเรื่อง", "summary": "สรุปย่อ", "type": "howto", "category": "data-catalog", "markdown": "เนื้อหา " * 5, "sources": src}
    assert "สร้างร่างแล้ว" in call(h, "km_create_draft", new).content[0].text
    assert seen[0] == ("POST", "/api/km/v1/drafts", {**new, "markdown": new["markdown"]})
    assert "ผูกแหล่งที่มาแล้ว" in call(h, "km_append_draft", {"id": "7QX2AB", "version": "v1", "sources": src[:1]}).content[0].text
    assert seen[1] == ("POST", "/api/km/v1/drafts/7QX2AB/append", {"version": "v1", "sources": src[:1]})
    assert call(h, "km_create_draft", {**new, "sources": [{"ref": "x"}]}).is_error
    assert len(seen) == 2


def test_check_sources():
    r = call(ok({"recorded": [{"ref": "GDC-2026-000001", "label": "GDC-2026-000001", "id": None, "title": None}], "new": ["GDC-2026-000002"]}), "km_check_sources", {"refs": ["GDC-2026-000001", "GDC-2026-000002"]})
    assert "มีแล้ว GDC-2026-000001" in r.content[0].text and r.structured_content["new"] == ["GDC-2026-000002"]


def test_documents(tmp_path, monkeypatch):
    import docx

    monkeypatch.setenv("KM_DOC_DIRS", str(tmp_path / "ok"))
    (tmp_path / "ok").mkdir()
    f = tmp_path / "ok" / "เกณฑ์.docx"
    d = docx.Document()
    d.add_heading("หัวข้อ", 1)
    d.add_paragraph("ข้อหนึ่ง", style="List Bullet")
    t = d.add_table(2, 2)
    t.cell(0, 0).text, t.cell(0, 1).text, t.cell(1, 0).text = "ก", "ข", "1|2"
    d.save(f)
    r = call(ok({}), "km_read_document", {"path": str(f)})
    s = r.structured_content
    assert s["label"] == "เกณฑ์.docx" and s["ref"].startswith("sha256:") and s["parts"] == 1
    assert "## หัวข้อ" in s["markdown"] and "- ข้อหนึ่ง" in s["markdown"] and "| 1\\|2 |" in s["markdown"]
    copy = tmp_path / "ok" / "ชื่อใหม่.docx"
    copy.write_bytes(f.read_bytes())
    assert call(ok({}), "km_read_document", {"path": str(copy)}).structured_content["ref"] == s["ref"]

    out = tmp_path / "out.docx"
    out.write_bytes(f.read_bytes())
    bad = tmp_path / "ok" / "เสีย.pdf"
    bad.write_bytes(b"not pdf")
    txt = tmp_path / "ok" / "a.txt"
    txt.write_text("x")
    for p, msg in [(out, "นอกโฟลเดอร์"), (tmp_path / "ok" / ".." / "out.docx", "นอกโฟลเดอร์"), (bad, "อ่านไฟล์ไม่ได้"), (txt, "เฉพาะ"), (tmp_path / "ok" / "none.pdf", "ไม่พบ")]:
        r = call(ok({}), "km_read_document", {"path": str(p)})
        assert r.is_error and msg in r.content[0].text, p
    assert call(ok({}), "km_read_document", {"path": str(f), "part": 2}).is_error


def test_scanned_pdf(tmp_path, monkeypatch):
    from pypdf import PdfWriter

    monkeypatch.setenv("KM_DOC_DIRS", str(tmp_path))
    w = PdfWriter()
    w.add_blank_page(100, 100)
    w.write(tmp_path / "s.pdf")
    assert "สแกน" in call(ok({}), "km_read_document", {"path": str(tmp_path / "s.pdf")}).content[0].text


def test_tools_annotations():
    async def go():
        async with Client(create_server()) as c:
            return (await c.list_tools()).tools

    tools = asyncio.run(go())
    assert sorted(t.name for t in tools) == ["km_add_draft_image", "km_add_draft_pdf_images", "km_append_draft", "km_check_sources", "km_create_draft", "km_find_drafts", "km_get_draft", "km_get_knowledge", "km_list_pdf_images", "km_read_document", "km_replace_text", "km_search"]
    assert all(t.output_schema and t.annotations.destructive_hint is False for t in tools)
    assert {t.name for t in tools if not t.annotations.read_only_hint} == {"km_create_draft", "km_append_draft", "km_add_draft_image", "km_add_draft_pdf_images", "km_replace_text"}


def test_search():
    seen = []

    def h(req):
        seen.append(req)
        return httpx2.Response(200, json={"items": [ITEM], "total": 1, "match": "full", "next_cursor": None})

    r = call(h, "km_search", {"query": "คู่มือ", "unit": "กจร"})
    assert not r.is_error
    assert r.structured_content["items"][0]["id"] == "7QX2AB"
    assert "คู่มือนำเข้าชุดข้อมูล" in r.content[0].text and "ถึงรอบทบทวน" in r.content[0].text
    assert dict(seen[0].url.params) == {"query": "คู่มือ", "unit": "กจร", "limit": "5"}
    assert seen[0].headers["authorization"] == f"Bearer {TOKEN}"


def test_read():
    r = call(ok(DOC), "km_get_knowledge", {"id": "7QX2AB"})
    assert r.structured_content["markdown"].startswith("## หัวข้อ")
    assert "cursor=abc" in r.content[0].text and "ตอนที่ 1/2" in r.content[0].text


@pytest.mark.parametrize("tool,args", [
    ("km_search", {"query": "ก", "limit": 21}), ("km_search", {"query": ""}), ("km_search", {}),
    ("km_get_knowledge", {"id": "../x"}), ("km_get_knowledge", {"id": "search"}),
])
def test_bad_input_never_reaches_api(tool, args):
    def h(req):
        raise AssertionError("ไม่ควรถูกเรียก")

    assert call(h, tool, args).is_error


@pytest.mark.parametrize("status,body,text", [
    (401, {}, "ออกโทเคนใหม่"), (404, {}, "ไม่พบ"), (429, {}, "ถี่"), (500, {}, "500"), (302, {}, "302"), (403, {"error": {"message": "อ่านได้อย่างเดียว"}}, "อ่านได้อย่างเดียว"),
    (400, {"error": {"message": "type ต้องเป็น sop"}}, "type ต้องเป็น sop"), (409, {"error": {"message": "เริ่มอ่านใหม่"}}, "เริ่มอ่านใหม่"),
])
def test_errors(status, body, text):
    calls = []

    def h(req):
        calls.append(1)
        return httpx2.Response(status, json=body, headers={"location": "https://evil.example/"})

    r = call(h, "km_search", {"query": "ก"})
    assert r.is_error and text in r.content[0].text and TOKEN not in r.content[0].text
    assert len(calls) == 1


def test_unreachable_and_no_token():
    def h(req):
        raise httpx2.ConnectError("secret detail")

    r = call(h, "km_search", {"query": "ก"})
    assert r.is_error and "ติดต่อ" in r.content[0].text and "secret" not in r.content[0].text
    settings.delete_token()
    assert "login" in call(h, "km_search", {"query": "ก"}).content[0].text


@pytest.mark.parametrize("url", ["http://km.example.go.th", "ftp://x", "https://u:p@x", "https://x/path", "http://localhost.evil.com", ""])
def test_base_url_rejected(monkeypatch, url):
    monkeypatch.setenv("KM_BASE_URL", url)
    with pytest.raises(settings.KmError):
        settings.base_url()


def test_token_is_per_site(monkeypatch):
    monkeypatch.setenv("KM_BASE_URL", "https://km.example.go.th")
    with pytest.raises(settings.KmError):
        settings.token()
    with pytest.raises(settings.KmError):
        settings.save_token("รหัสผ่าน")


def test_stdio_both_protocols():
    """เปิดโปรแกรมจริง stdout ต้องมีแต่ JSON UTF-8 และตอบทั้งโพรโทคอลเก่าและใหม่"""
    meta = {"io.modelcontextprotocol/protocolVersion": "2026-07-28", "io.modelcontextprotocol/clientInfo": {"name": "t", "version": "1"}, "io.modelcontextprotocol/clientCapabilities": {}}
    old = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
    ]
    new = [{"jsonrpc": "2.0", "id": 1, "method": "server/discover", "params": {"_meta": meta}}, {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {"_meta": meta}}]
    for msgs in (old, new):
        p = subprocess.Popen([sys.executable, "-c", "from km_gsic_mcp import main; main()"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env={**os.environ, "PYTHONUTF8": "0"})
        out = {}
        try:
            for m in msgs:
                p.stdin.write(json.dumps(m, ensure_ascii=False).encode() + b"\n")
                p.stdin.flush()
                if "id" in m:
                    out[m["id"]] = json.loads(p.stdout.readline().decode("utf-8"))
        finally:
            p.stdin.close()
            p.wait(20)
        assert "result" in out[1], out[1]
        tools = out[2]["result"]["tools"]
        assert {t["name"] for t in tools} >= {"km_search", "km_get_knowledge"}
        assert "คลังความรู้" in next(t for t in tools if t["name"] == "km_search")["description"]
