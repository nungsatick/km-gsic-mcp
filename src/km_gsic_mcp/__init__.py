"""km-gsic-mcp: ค้นและอ่านความรู้ของ GSIC Knowledge Hub ผ่าน MCP"""

import argparse
import getpass
import sys

from . import settings


def main() -> None:
    p = argparse.ArgumentParser(prog="km-gsic-mcp", description="MCP สำหรับค้นและอ่าน GSIC Knowledge Hub")
    p.add_argument(
        "command", nargs="?", default="serve", choices=["serve", "login", "logout", "check"],
        help="serve: เปิดเซิร์ฟเวอร์ (ค่าเริ่มต้น) · login: เก็บโทเคน · logout: ลบโทเคน · check: ทดสอบการเชื่อมต่อ",
    )
    command = p.parse_args().command
    try:
        if command == "serve":
            from .server import create_server

            create_server().run("stdio")
            return
        for s in (sys.stdout, sys.stderr):
            s.reconfigure(encoding="utf-8")
        if command == "login":
            print(f"ระบบ: {settings.base_url()}")
            settings.save_token(getpass.getpass("วางโทเคนแล้วกด Enter (ไม่แสดงบนจอ): "))
            print("เก็บโทเคนในคลังรหัสของเครื่องแล้ว ลองคำสั่ง check")
        elif command == "logout":
            print("ลบโทเคนออกจากเครื่องแล้ว" if settings.delete_token() else "ไม่มีโทเคนในเครื่อง")
            print("ถ้าเลิกใช้ ให้เพิกถอนในหน้าโทเคน MCP ด้วย")
        else:
            from .api import KmApi

            print(f"เชื่อมต่อได้ {settings.base_url()} ({KmApi().check()})")
    except settings.KmError as e:
        sys.exit(str(e))
