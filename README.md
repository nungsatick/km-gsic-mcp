# km-gsic-mcp

ให้ Claude Desktop, Codex, Antigravity หรือแอปที่รองรับ MCP ค้น อ่าน และสร้างร่างความรู้ใน GSIC Knowledge Hub ทำได้ไม่เกินสิทธิ์ของเจ้าของโทเคน และเผยแพร่แทนคนไม่ได้

| เครื่องมือ | หน้าที่ |
|---|---|
| `km_search` | ค้นความรู้ กรองตามประเภท หมวด กลุ่มงาน ปี |
| `km_get_knowledge` | อ่านฉบับเผยแพร่เป็น Markdown เรื่องยาวแบ่งเป็นตอน |
| `km_read_document` | อ่าน docx/pdf บนเครื่อง (ไม่รองรับเอกสารสแกน) |
| `km_list_pdf_images` | ดูลำดับและขนาดภาพฝังในหน้า PDF ที่เลือก |
| `km_check_sources` * | ตรวจว่าเลขเคสหรือไฟล์ใดบันทึกแล้ว |
| `km_find_drafts` * `km_get_draft` * | หาและอ่านร่างเดิม |
| `km_create_draft` * | สร้างร่างจากหลายแหล่งที่มา |
| `km_append_draft` * | ต่อเติมเรื่องเดิม หรือผูกแหล่งที่มาเพิ่ม |
| `km_add_draft_image` * | อัปโหลดไฟล์ภาพหรือสกัดภาพจากหน้า PDF แล้วฝังท้ายเนื้อหาร่าง |
| `km_add_draft_pdf_images` * | เลือกหลายภาพจาก PDF เดียวและฝังท้ายร่างพร้อมกัน |
| `km_replace_text` * | แทนคำในชื่อ สรุป และเนื้อหา (เป็นร่างให้คนตรวจ) |

\* ต้องใช้โทเคนขอบเขต "อ่าน และสร้างหรือต่อเติมร่าง" ออกได้เฉพาะบัญชีที่เขียนความรู้ได้

เรียก `km_get_draft` เพื่อรับ `version` แล้วส่ง `id`, `version`, `path` (พาธเต็ม) และ `alt` ให้ `km_add_draft_image` เพิ่ม `caption` เพื่อระบุคำบรรยายหรือที่มาได้ เมื่อเพิ่มหลายภาพ ให้ใช้ `version` จากผลล่าสุดทุกครั้ง เปิด `preview_url` เพื่อตรวจภาพในร่าง

รองรับภาพนิ่ง PNG, JPEG และ WebP สูงสุด 5 MiB และ 20 ล้านพิกเซลต่อภาพ อ่านไฟล์จาก Downloads, Documents หรือ Desktop ตามค่าเริ่มต้น กำหนดโฟลเดอร์เองผ่าน `KM_DOC_DIRS` ได้

สำหรับ PDF ให้ส่งพาธของ PDF เป็น `path` และเลือก `page` โดยนับหน้าแรกของไฟล์เป็น 1 ถ้ามีหลายภาพ ใช้ `km_list_pdf_images` ดูลำดับและขนาด แล้วส่ง `image_index` ของภาพที่ต้องการ เครื่องมือสกัดเฉพาะภาพที่ฝังใน PDF และส่งภาพจากหน่วยความจำ รองรับ PDF สูงสุด 20 MiB และ 300 หน้า

เมื่อเลือกหลายภาพจาก PDF เดียว ให้ใช้ `km_add_draft_pdf_images` พร้อม `id`, `version`, `path` และ `selections` โดยแต่ละรายการระบุ `page`, `image_index` เมื่อหน้านั้นมีหลายภาพ, `alt` และ `caption` ตามต้องการ รองรับสูงสุด 10 ภาพ รวมไม่เกิน 15 MiB ภาพจะถูกฝังตามลำดับที่ส่ง และทั้งชุดบันทึกในครั้งเดียว

## ติดตั้ง

ต้องมี [uv](https://docs.astral.sh/uv/) (uv จัดการ Python 3.13 ให้) เปิด PowerShell ในโฟลเดอร์นี้

1. ติดตั้งแพ็กเกจตามรุ่นที่ล็อกไว้

   ```powershell
   uv sync --locked --no-dev
   ```

2. ถ้าระบบไม่ได้อยู่ที่ `http://localhost:3100` ตั้งที่อยู่ก่อน (ต้องเป็น https)

   ```powershell
   $env:KM_BASE_URL = "https://ที่อยู่ระบบ"
   ```

3. ออกโทเคนในเว็บที่ **โปรไฟล์ › โทเคน MCP** แล้วเก็บลงเครื่อง (Windows Credential Manager) ห้ามวางโทเคนในแชตหรือไฟล์ตั้งค่า

   ```powershell
   uv run --locked km-gsic-mcp login
   ```

4. ทดสอบ

   ```powershell
   uv run --locked km-gsic-mcp check
   ```

## ต่อกับแอป

ทำขั้น "ติดตั้ง" ให้เสร็จก่อน แล้วเตรียม 2 ค่านี้

- **เส้นทางเต็มของโฟลเดอร์นี้** เช่น `C:\Users\ชื่อผู้ใช้\km-gsic-mcp` ในตัวอย่างข้างล่างแทนด้วย `C:\path\to\km-gsic-mcp` (ใน JSON ต้องเขียน `\` เป็น `\\` ทุกตัว)
- **`KM_BASE_URL`** ให้ตรงกับตอน `login` เพราะโทเคนเก็บแยกตามที่อยู่ระบบ

ทั้ง 3 แอปเรียกคำสั่งเดียวกัน ห้ามใส่โทเคนลงในไฟล์ตั้งค่า โปรแกรมอ่านโทเคนจาก Windows Credential Manager เอง
ถ้าแอปหา `uv` ไม่เจอ ให้ใส่เส้นทางเต็มของ `uv.exe` แทน `"uv"` (ดูได้จาก `(Get-Command uv).Source` ใน PowerShell)

### Claude Desktop

1. เปิด **Settings › Developer › Edit Config** จะเปิดไฟล์ `%APPDATA%\Claude\claude_desktop_config.json`
2. เพิ่ม `km-gsic` ใน `mcpServers` (ถ้ามีเซิร์ฟเวอร์อื่นอยู่แล้ว ให้เพิ่มต่อในวงเล็บเดิม อย่าสร้าง `mcpServers` ซ้ำ)

   ```json
   {
     "mcpServers": {
       "km-gsic": {
         "command": "uv",
         "args": ["run", "--project", "C:\\path\\to\\km-gsic-mcp", "--locked", "km-gsic-mcp"],
         "env": { "KM_BASE_URL": "http://localhost:3100" }
       }
     }
   }
   ```

3. ปิด Claude Desktop ให้สนิท (คลิกขวาที่ไอคอนในถาด › Quit) แล้วเปิดใหม่
4. ตรวจผล: ในหน้าแชต กดปุ่ม **+ › Connectors** ต้องเห็น `km-gsic` เปิดอยู่

### Codex

เลือกวิธีใดวิธีหนึ่ง

**ก. ใช้คำสั่ง** (PowerShell)

```powershell
codex mcp add km-gsic --env KM_BASE_URL=http://localhost:3100 -- uv run --project "C:\path\to\km-gsic-mcp" --locked km-gsic-mcp
```

**ข. แก้ไฟล์** `%USERPROFILE%\.codex\config.toml` (ใช้ร่วมกันทั้ง Codex CLI, แอป และส่วนขยายใน VS Code)

```toml
[mcp_servers.km-gsic]
command = "uv"
args = ["run", "--project", 'C:\path\to\km-gsic-mcp', "--locked", "km-gsic-mcp"]
env = { KM_BASE_URL = "http://localhost:3100" }
```

ตรวจผล: รัน `codex mcp list` ต้องเห็น `km-gsic` หรือพิมพ์ `/mcp` ในหน้าแชตของ Codex

### Antigravity

1. ที่แผง Agent ด้านข้าง กด **… › MCP Servers › Manage MCP Servers › View raw config** จะเปิดไฟล์ `mcp_config.json`
   (ไฟล์ส่วนกลางอยู่ที่ `%USERPROFILE%\.gemini\config\mcp_config.json` ถ้าต้องการใช้เฉพาะโปรเจกต์ ใช้ `.agents\mcp_config.json` ในโฟลเดอร์โปรเจกต์)
2. เพิ่ม `km-gsic` ใน `mcpServers` รูปแบบเดียวกับ Claude Desktop

   ```json
   {
     "mcpServers": {
       "km-gsic": {
         "command": "uv",
         "args": ["run", "--project", "C:\\path\\to\\km-gsic-mcp", "--locked", "km-gsic-mcp"],
         "env": { "KM_BASE_URL": "http://localhost:3100" }
       }
     }
   }
   ```

3. บันทึกไฟล์ แล้วกด Refresh ในหน้า Manage MCP Servers ต้องเห็น `km-gsic` พร้อมรายชื่อเครื่องมือ

### ถ้าเชื่อมต่อไม่ได้

- รัน `uv run --locked km-gsic-mcp check` ในโฟลเดอร์นี้ก่อน ถ้าคำสั่งนี้ไม่ผ่าน แอปก็จะใช้ไม่ได้
- ขึ้นว่าไม่มีโทเคนหรือโทเคนหมดอายุ: ออกโทเคนใหม่ในเว็บ แล้วรัน `login` อีกครั้ง โดยตั้ง `KM_BASE_URL` ให้ตรงกับไฟล์ตั้งค่าของแอป
- แก้ไฟล์ตั้งค่าแล้วต้องเปิดแอปใหม่ทุกครั้ง

## ตัวอย่างคำสั่งในแอป

- "อ่านเคสที่ปิดแล้วจากระบบช่วยเหลือในเบราว์เซอร์ รวมเคสเรื่องเดียวกัน แล้วสร้างร่างใน KM ข้ามเคสที่เคยบันทึก" (แอปต้องควบคุมเบราว์เซอร์ได้ หรือวางไฟล์ CSV ให้)
- "สรุปไฟล์ C:\Users\ชื่อ\Downloads\เอกสาร.docx แล้วสร้างร่างใน KM"

## ความปลอดภัย

- ร่างใหม่เป็นชั้น "ภายในศูนย์ฯ" ติดป้าย AI ช่วยร่าง เลขเคสหรือไฟล์หนึ่งบันทึกได้เรื่องเดียว
- ระบบปฏิเสธเนื้อหาที่มีเลข IP อีเมล โทรศัพท์ เลขประจำตัวประชาชน หรือรหัสผ่าน ตามรูปแบบ แต่ตรวจชื่อบุคคลไม่ได้ ผู้ตรวจต้องดูเอง
- อ่านเอกสารได้เฉพาะ Downloads Documents Desktop (เปลี่ยนด้วย `KM_DOC_DIRS` คั่นด้วย `;`)
- สิทธิ์ ชั้นข้อมูล และสถานะตัดสินที่ KM API ค่าเริ่มต้นส่งเฉพาะชั้นสาธารณะ (ฝั่งเว็บตั้ง `KM_MCP_LEVELS`)
- เนื้อหาที่อ่านอาจถูกแอปส่งเข้าโมเดลบนคลาวด์
- โทเคนใช้ได้ไม่เกิน 90 วัน เพิกถอนได้ทันทีในเว็บ `km-gsic-mcp logout` ลบเฉพาะในเครื่อง
- โทเคนเก็บแยกตามที่อยู่ระบบ ไม่ตาม redirect และไม่เขียนลง log

## ทดสอบ

```powershell
uv run --locked pytest
```

## KM API

ส่ง `Authorization: Bearer <โทเคน>` ผิดพลาดตอบ `{"error":{"code","message"}}` สถานะ 400 (คำขอผิด) 401 (โทเคน) 404 (ไม่พบหรือไม่มีสิทธิ์) 409 (เนื้อหาเปลี่ยนระหว่างอ่าน) 429 (เกิน 60 ครั้งต่อนาที)

- `GET /api/km/v1/knowledge/search?query=&type=&category=&unit=&year=&limit=&cursor=`
- `GET /api/km/v1/knowledge/{id}?cursor=`
- `POST /api/km/v1/sources/check` `{refs}`
- `GET /api/km/v1/drafts?query=` · `GET /api/km/v1/drafts/{id}?cursor=`
- `POST /api/km/v1/drafts` `{title, summary, type, category, markdown, sources:[{ref,label}]}`
- `POST /api/km/v1/drafts/{id}/append` `{version, sources, markdown?}`
- `POST /api/km/v1/drafts/{id}/images` `{version, image, alt, caption?}` โดย `image` เป็น Base64
- เส้นทางเดียวกันรับ `{version, images: [{image, alt, caption?}, ...]}` เพื่อฝังหลายภาพและคืน `images` ตามลำดับเดิม
- `POST /api/km/v1/drafts/{id}/replace` `{version, replacements:[{find, replace}]}`

## สัญญาอนุญาต

[MIT](LICENSE)
