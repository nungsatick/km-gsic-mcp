"""เลือกภาพฝังในหน้า PDF โดยเก็บข้อมูลภาพไว้ในหน่วยความจำ"""

from collections.abc import Iterator
from io import BytesIO

from pypdf import PageObject, PdfReader
from pypdf.generic import DictionaryObject

from .documents import MAX_BYTES, open_pdf, read_local_file
from .settings import KmError

MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_IMAGE_PIXELS = 20_000_000
MAX_PAGE_IMAGES = 100
MAX_BATCH_IMAGES = 10
MAX_BATCH_BYTES = 15 * 1024 * 1024
ImageKey = str | list[str]


def _read_pdf(path: str) -> tuple[str, PdfReader]:
    name, data = read_local_file(path, (".pdf",), MAX_BYTES)
    try:
        return name, open_pdf(data)
    except KmError:
        raise
    except Exception as e:
        raise KmError("อ่าน PDF ไม่ได้ ไฟล์อาจเสียหรือรูปแบบไม่รองรับ") from e


def _page_images(reader: PdfReader, page: int) -> tuple[PageObject, list[ImageKey]]:
    try:
        if not 1 <= page <= len(reader.pages):
            raise KmError(f"เลขหน้าต้องอยู่ในช่วง 1–{len(reader.pages)} ตามลำดับหน้าไฟล์ PDF")
        selected = reader.pages[page - 1]
        keys = selected.images.keys()
    except KmError:
        raise
    except Exception as e:
        raise KmError("อ่าน PDF ไม่ได้ ไฟล์อาจเสียหรือรูปแบบไม่รองรับ") from e
    if len(keys) > MAX_PAGE_IMAGES:
        raise KmError(f"หน้านี้มีภาพฝังเกิน {MAX_PAGE_IMAGES} ภาพ")
    return selected, keys


def _size(page: PageObject, key: ImageKey) -> tuple[int | None, int | None]:
    if isinstance(key, str) and key.startswith("~"):
        return page.images[key].image.size
    obj: DictionaryObject = page
    for name in [key] if isinstance(key, str) else key:
        obj = obj["/Resources"]["/XObject"][name]
    return int(obj["/Width"]), int(obj["/Height"])


def list_images(path: str, page: int) -> dict:
    name, reader = _read_pdf(path)
    selected, keys = _page_images(reader, page)
    images = []
    for index, key in enumerate(keys, start=1):
        try:
            width, height = _size(selected, key)
        except (KeyError, AttributeError, OverflowError, TypeError, ValueError):
            width = height = None
        images.append({
            "index": index, "name": key if isinstance(key, str) else "/".join(k.lstrip("/") for k in key),
            "width": width, "height": height,
        })
    return {"label": name, "page": page, "images": images}


def extract_image(path: str, page: int, index: int | None) -> bytes:
    return next(extract_images(path, [(page, index)]))


def extract_images(path: str, selections: list[tuple[int, int | None]]) -> Iterator[bytes]:
    _, reader = _read_pdf(path)
    pages: dict[int, tuple[PageObject, list[ImageKey]]] = {}
    total_bytes = 0
    for page, index in selections:
        try:
            if page not in pages:
                pages[page] = _page_images(reader, page)
            selected, keys = pages[page]
            data = _extract_image(selected, keys, index)
        except KmError as e:
            raise KmError(f"หน้า {page}: {e}") from e
        total_bytes += len(data)
        if total_bytes > MAX_BATCH_BYTES:
            raise KmError("ขนาดภาพรวมต้องไม่เกิน 15 MiB")
        yield data


def _extract_image(selected: PageObject, keys: list[ImageKey], index: int | None) -> bytes:
    if not keys:
        raise KmError("ไม่มีภาพฝังสำหรับสกัด")
    if index is None and len(keys) > 1:
        raise KmError(f"มี {len(keys)} ภาพ ใช้ km_list_pdf_images แล้วระบุ image_index ของภาพที่ต้องการ")
    index = 1 if index is None else index
    if not 1 <= index <= len(keys):
        raise KmError(f"image_index ต้องอยู่ในช่วง 1–{len(keys)}")
    key = keys[index - 1]
    try:
        width, height = _size(selected, key)
        if width is not None and height is not None and width * height > MAX_IMAGE_PIXELS:
            raise KmError("ภาพต้องมีขนาดไม่เกิน 20 ล้านพิกเซล")
        source = selected.images[key]
        image = source.image
        if image.width * image.height > MAX_IMAGE_PIXELS:
            raise KmError("ภาพต้องมีขนาดไม่เกิน 20 ล้านพิกเซล")
        if image.format in ("PNG", "JPEG", "WEBP") and image.mode != "CMYK" and len(source.data) <= MAX_IMAGE_BYTES:
            return source.data
        with BytesIO() as out:
            mode = "RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB"
            image.convert(mode).save(out, format="WEBP", quality=90)
            data = out.getvalue()
    except KmError:
        raise
    except Exception as e:
        raise KmError("สกัดภาพนี้จาก PDF ไม่สำเร็จ ลองเลือกภาพอื่น") from e
    if len(data) > MAX_IMAGE_BYTES:
        raise KmError("ภาพหลังสกัดต้องไม่เกิน 5 MiB")
    return data
