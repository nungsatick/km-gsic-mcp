"""ที่อยู่ระบบและโทเคน โทเคนเก็บในคลังรหัสของระบบปฏิบัติการเท่านั้น"""

import os
import re
from urllib.parse import urlsplit

import keyring
import keyring.errors

SERVICE = "km-gsic-mcp"


class KmError(Exception):
    """ข้อผิดพลาดที่แสดงให้ผู้ใช้เห็นได้ ไม่มีโทเคนหรือเนื้อหา"""


def base_url() -> str:
    url = os.environ.get("KM_BASE_URL", "http://localhost:3100").strip().rstrip("/")
    u = urlsplit(url)
    local = u.hostname in ("localhost", "127.0.0.1", "::1")
    if not u.hostname or u.username or u.path or u.query or not (u.scheme == "https" or (u.scheme == "http" and local)):
        raise KmError("KM_BASE_URL ต้องเป็น https:// หรือ http://localhost และไม่มีเส้นทางต่อท้าย")
    return url


# เก็บแยกตามที่อยู่ระบบ โทเคนของระบบหนึ่งจึงไม่ถูกส่งไปอีกระบบ
def token() -> str:
    try:
        value = keyring.get_password(SERVICE, base_url())
    except keyring.errors.KeyringError as e:
        raise KmError("เปิดคลังรหัสของเครื่องไม่ได้") from e
    if not value:
        raise KmError("ยังไม่มีโทเคน ออกที่ พื้นที่ของฉัน › โทเคน MCP แล้วใช้คำสั่ง km-gsic-mcp login")
    return value


def save_token(value: str) -> None:
    value = value.strip()
    if not re.fullmatch(r"kmgsic_[\w-]{43}", value, re.ASCII):
        raise KmError("รูปแบบโทเคนไม่ถูกต้อง คัดลอกใหม่ทั้งบรรทัด")
    try:
        keyring.set_password(SERVICE, base_url(), value)
    except keyring.errors.KeyringError as e:
        raise KmError("เก็บโทเคนในคลังรหัสของเครื่องไม่ได้") from e


def delete_token() -> bool:
    try:
        keyring.delete_password(SERVICE, base_url())
        return True
    except keyring.errors.PasswordDeleteError:
        return False
    except keyring.errors.KeyringError as e:
        raise KmError("เปิดคลังรหัสของเครื่องไม่ได้") from e
