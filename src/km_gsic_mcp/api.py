"""ตัวเรียก KM API สิทธิ์ทั้งหมดตัดสินที่ฝั่ง API"""

from importlib.metadata import version
from typing import Any
from urllib.parse import quote

import httpx2

from . import settings
from .settings import KmError

HINT = {
    401: "โทเคนหมดอายุหรือถูกเพิกถอน ออกโทเคนใหม่ที่ พื้นที่ของฉัน › โทเคน MCP แล้วใช้คำสั่ง km-gsic-mcp login",
    404: "ไม่พบความรู้นี้ หรือไม่มีสิทธิ์อ่านผ่านช่องทางนี้",
    429: "เรียกถี่เกินไป รอ 1 นาทีแล้วลองใหม่",
}


class KmApi:
    def __init__(self, transport: httpx2.BaseTransport | None = None):
        # ไม่ตาม redirect เพื่อไม่ให้โทเคนไปที่อื่น
        self._http = httpx2.Client(
            base_url=settings.base_url(), timeout=15, follow_redirects=False, transport=transport,
            headers={"user-agent": f"km-gsic-mcp/{version('km-gsic-mcp')}"},
        )

    def _send(self, path: str, params: dict[str, Any], body: Any, bearer: str) -> httpx2.Response:
        try:
            return self._http.request(
                "GET" if body is None else "POST", f"/api/km/v1/{path}", headers={"authorization": f"Bearer {bearer}"},
                params={k: v for k, v in params.items() if v is not None}, json=body,
            )
        except httpx2.HTTPError as e:
            raise KmError("ติดต่อ GSIC Knowledge Hub ไม่ได้ ตรวจเครือข่ายหรือ KM_BASE_URL") from e

    def _call(self, path: str, params: dict[str, Any] | None = None, body: Any = None) -> dict[str, Any]:
        r = self._send(path, params or {}, body, settings.token())
        if r.status_code in HINT:
            raise KmError(HINT[r.status_code])
        try:
            body = r.json()
        except ValueError:
            body = None
        if r.status_code == 200 and isinstance(body, dict):
            return body
        if r.status_code in (400, 403, 409, 413) and isinstance(body, dict):
            raise KmError(str((body.get("error") or {}).get("message") or "คำขอไม่ถูกต้อง")[:2000])
        raise KmError(f"GSIC Knowledge Hub ตอบผิดปกติ ({r.status_code})")

    def search(self, **params: Any) -> dict[str, Any]:
        return self._call("knowledge/search", params)

    def read(self, id: str, cursor: str | None) -> dict[str, Any]:
        return self._call(f"knowledge/{quote(id, safe='')}", {"cursor": cursor})

    def check_sources(self, refs: list[str]) -> dict[str, Any]:
        return self._call("sources/check", body={"refs": refs})

    def find_drafts(self, query: str | None) -> dict[str, Any]:
        return self._call("drafts", {"query": query})

    def read_draft(self, id: str, cursor: str | None) -> dict[str, Any]:
        return self._call(f"drafts/{quote(id, safe='')}", {"cursor": cursor})

    def create_draft(self, body: dict[str, Any]) -> dict[str, Any]:
        return self._call("drafts", body=body)

    def append_draft(self, id: str, body: dict[str, Any]) -> dict[str, Any]:
        return self._call(f"drafts/{quote(id, safe='')}/append", body=body)

    def add_draft_image(self, id: str, body: dict[str, Any]) -> dict[str, Any]:
        return self._call(f"drafts/{quote(id, safe='')}/images", body=body)

    def replace_text(self, id: str, body: dict[str, Any]) -> dict[str, Any]:
        return self._call(f"drafts/{quote(id, safe='')}/replace", body=body)

    def check(self) -> str:
        self._call("knowledge/search", {"query": "ทดสอบ", "limit": 1})
        return "โทเคนใช้ได้"
