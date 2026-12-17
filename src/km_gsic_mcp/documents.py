"""อ่าน docx และ pdf จากโฟลเดอร์ที่อนุญาตบนเครื่องผู้ใช้"""

import hashlib
import io
import os
import zipfile
from collections.abc import Iterator
from pathlib import Path

from .settings import KmError

MAX_BYTES = 20 * 1024 * 1024
MAX_UNZIPPED = 100 * 1024 * 1024
MAX_PAGES = 300
PART = 12_000


def allowed_dirs() -> list[Path]:
    env = os.environ.get("KM_DOC_DIRS", "").strip()
    home = Path.home()
    dirs = [Path(d) for d in env.split(os.pathsep) if d.strip()] if env else [home / n for n in ("Downloads", "Documents", "Desktop")]
    return [d.resolve() for d in dirs]


def read_local_file(path: str, suffixes: tuple[str, ...], max_bytes: int) -> tuple[str, bytes]:
    try:
        candidate = Path(path.strip().strip('"'))
        if not candidate.is_absolute():
            raise ValueError
        p = candidate.resolve(strict=True)
    except (OSError, ValueError):
        raise KmError("ไม่พบไฟล์ ใส่เส้นทางเต็มของไฟล์") from None
    if p.suffix.lower() not in suffixes:
        raise KmError(f"อ่านได้เฉพาะไฟล์ {', '.join(suffixes)}")
    if not any(p.is_relative_to(d) for d in allowed_dirs()):
        raise KmError("ไฟล์อยู่นอกโฟลเดอร์ที่อนุญาต (ตั้งได้ด้วย KM_DOC_DIRS)")
    try:
        if not p.is_file():
            raise KmError("เส้นทางนี้ต้องเป็นไฟล์")
        if p.stat().st_size > max_bytes:
            raise KmError(f"ไฟล์ต้องไม่เกิน {max_bytes // (1024 * 1024)} MiB")
        with p.open("rb") as file:
            data = file.read(max_bytes + 1)
    except OSError as e:
        raise KmError("เปิดไฟล์ไม่ได้ อาจเปิดค้างอยู่ในโปรแกรมอื่น") from e
    if len(data) > max_bytes:
        raise KmError(f"ไฟล์ต้องไม่เกิน {max_bytes // (1024 * 1024)} MiB")
    return p.name, data


def _docx(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if sum(i.file_size for i in z.infolist()) > MAX_UNZIPPED:
            raise KmError("ไฟล์มีขนาดหลังคลายเกินกำหนด")
    import docx
    from docx.table import Table

    def lines() -> Iterator[str]:
        for item in docx.Document(io.BytesIO(data)).iter_inner_content():
            if isinstance(item, Table):
                rows = [[c.text.replace("\n", " ").replace("|", "\\|").strip() for c in r.cells] for r in item.rows]
                for i, r in enumerate(rows):
                    yield f"| {' | '.join(r)} |" + ("\n|" + " --- |" * len(r) if i == 0 else "")
                yield ""
                continue
            text = item.text.strip()
            if not text:
                continue
            style = (item.style.name if item.style else "") or ""
            if style.startswith("Heading ") and style[8:].isdigit():
                yield f"\n{'#' * min(6, int(style[8:]) + 1)} {text}\n"
            elif style.startswith("List") or item._p.pPr is not None and item._p.pPr.numPr is not None:
                yield f"- {text}"
            else:
                yield f"{text}\n"

    return "\n".join(lines())


def open_pdf(data: bytes):
    import logging

    from pypdf import PdfReader

    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    r = PdfReader(io.BytesIO(data))
    if r.is_encrypted and not r.decrypt(""):
        raise KmError("PDF มีรหัสผ่าน")
    if len(r.pages) > MAX_PAGES:
        raise KmError(f"PDF เกิน {MAX_PAGES} หน้า")
    return r


def _pdf(data: bytes) -> str:
    r = open_pdf(data)
    return "\n\n".join(f"[หน้า {i}]\n{t}" for i, p in enumerate(r.pages, 1) if (t := (p.extract_text() or "").strip()))


def read(path: str, part: int = 1) -> dict[str, object]:
    name, data = read_local_file(path, (".docx", ".pdf"), MAX_BYTES)
    try:
        text = (_docx if name.lower().endswith(".docx") else _pdf)(data).strip()
    except KmError:
        raise
    except Exception as e:  # ไฟล์เสียหรือผิดรูปแบบ ตัวอ่านโยนข้อผิดพลาดได้หลายชนิด
        raise KmError("อ่านไฟล์ไม่ได้ ไฟล์อาจเสียหรือไม่ตรงนามสกุล") from e
    if not text:
        raise KmError("ไม่พบข้อความในไฟล์ อาจเป็นเอกสารสแกน ซึ่งยังไม่รองรับ OCR")
    parts = -(-len(text) // PART)
    if not 1 <= part <= parts:
        raise KmError(f"part ต้องเป็น 1-{parts}")
    return {
        "ref": f"sha256:{hashlib.sha256(data).hexdigest()}", "label": name[:200], "part": part, "parts": parts,
        "markdown": text[(part - 1) * PART : part * PART],
    }
