# TDC Metadata Crawler

Web crawler สำหรับดึง metadata จาก Thailand Digital Collection (TDC) และบันทึกเป็น JSON files แยกไฟล์ต่อรายการ

## คุณสมบัติ

- ✅ **Rate Limiting**: ควบคุมความเร็วการ crawl (2-3 วินาที/request) เพื่อไม่กระทบบริการ
- ✅ **Resume Capability**: บันทึก checkpoint และสามารถเริ่มต่อจากจุดที่หยุดได้
- ✅ **Retry Mechanism**: ลองใหม่อัตโนมัติ 3 ครั้งพร้อม exponential backoff
- ✅ **Detailed Logging**: บันทึก log รายละเอียดทั้ง console และ file
- ✅ **Graceful Shutdown**: รองรับการหยุดด้วย Ctrl+C อย่างปลอดภัย
- ✅ **Progress Tracking**: แสดง progress และสถิติการ crawl
- ✅ **Error Handling**: จัดการ errors และเก็บรายการที่ failed แยกต่างหาก

## โครงสร้าง Project

```text
thailis-metadata-crawler/
├── config.yaml              # ไฟล์ configuration
├── requirements.txt         # Python dependencies
├── main.py                  # Entry point
├── src/
│   ├── __init__.py
│   ├── logger.py           # Logging module
│   ├── http_client.py      # HTTP client พร้อม rate limiting
│   ├── parser.py           # Metadata parser
│   ├── state_manager.py    # State & resume management
│   ├── api_analyzer.py     # API discovery tool
│   └── crawler.py          # Main crawler logic
├── output/
│   ├── metadata/           # JSON files (000001.json, 000002.json, ...)
│   ├── failed/             # Failed records
│   └── state/              # Crawler state for resume
└── logs/                   # Log files
```

## การติดตั้ง

### 1. Clone Repository (ถ้ามี) หรือใช้ไฟล์ที่มีอยู่

```bash
cd /Users/yod/Develop/thailis-metadata-crawler
```

### 2. สร้าง Virtual Environment

```bash
python3 -m venv venv
source venv/bin/activate  # macOS/Linux
# หรือ
venv\Scripts\activate  # Windows
```

### 3. ติดตั้ง Dependencies

```bash
pip install -r requirements.txt
```

## การใช้งาน

### ขั้นตอนที่ 1: วิเคราะห์ API (ครั้งแรกเท่านั้น)

ก่อนเริ่ม crawl ควรรัน API analyzer เพื่อค้นหา endpoints และโครงสร้างข้อมูล:

```bash
python main.py --analyze
```

ผลลัพธ์จะแสดงข้อมูล API structure และสร้างไฟล์ `sample_record.html` สำหรับศึกษาโครงสร้าง

**สำคัญ**: หลังจากรัน analyzer แล้ว ต้องปรับแต่ง `src/parser.py` ให้เข้ากับโครงสร้าง HTML จริงของ TDC

### ขั้นตอนที่ 2: ทดสอบ Crawler

ทดสอบกับข้อมูลจำนวนน้อยก่อน (เช่น 100 รายการ):

```bash
python main.py --start --test-limit 100
```

### ขั้นตอนที่ 3: Crawl ข้อมูลเต็มรูปแบบ

เมื่อมั่นใจว่าทำงานถูกต้องแล้ว เริ่ม crawl ทั้งหมด:

```bash
python main.py --start
```

### การ Resume หลังหยุด

หากต้องการหยุด (Ctrl+C) และเริ่มต่อภายหลัง:

```bash
python main.py --resume
```

## คำสั่งใช้งาน

### คำสั่งหลัก

```bash
# เริ่ม crawl ใหม่
python main.py --start

# Resume จากจุดที่หยุด
python main.py --resume

# ทดสอบกับข้อมูล 100 รายการ
python main.py --start --test-limit 100

# วิเคราะห์ API structure
python main.py --analyze

# ใช้ config file อื่น
python main.py --start --config my_config.yaml
```

### ดูความช่วยเหลือ

```bash
python main.py --help
```

## Configuration

แก้ไขไฟล์ `config.yaml` เพื่อปรับแต่งการทำงาน:

```yaml
# Rate limiting (วินาที/request)
rate_limit:
  min_delay: 2.0
  max_delay: 3.0

# Retry configuration
retry:
  max_attempts: 3
  backoff_factor: 2.0
  timeout: 30

# Checkpoint interval (บันทึก state ทุก N รายการ)
state:
  checkpoint_interval: 100

# Crawler configuration
crawler:
  total_records: 630984
  test_limit: null  # ตั้งเป็นตัวเลขเพื่อทดสอบ
```

## ผลลัพธ์

### JSON Output

แต่ละรายการจะถูกบันทึกเป็นไฟล์ JSON แยก:

```text
output/metadata/000001.json
output/metadata/000002.json
...
output/metadata/630984.json
```

### โครงสร้าง JSON

```json
{
  "id": "000001",
  "title": "ชื่อเรื่อง",
  "creator": "ผู้สร้าง",
  "contributor": "ผู้ร่วมสร้าง",
  "document_type": "ประเภทเอกสาร",
  "institute": "สถาบัน",
  "date_of_issue": "วันที่ออก",
  "subject": ["หัวเรื่อง1", "หัวเรื่อง2"],
  "description": "คำอธิบาย",
  "identifier": "รหัส",
  "source_url": "URL ต้นฉบับ",
  "crawled_at": "2026-01-04T10:30:00"
}
```

### State Files

- `output/state/crawler_state.json` - สถานะปัจจุบันของ crawler
- `output/failed/failed_records.json` - รายการที่ crawl ไม่สำเร็จ
- `logs/crawler_YYYYMMDD_HHMMSS.log` - Log files

## การ Monitor Progress

ระหว่างการ crawl จะแสดงข้อมูล progress ทุก 100 รายการ:

```text
INFO - Progress: 1000/630984 (0.16%) - Failed: 5
INFO - State saved: 1000 completed, 5 failed, 0.16% progress
```

## การจัดการ Errors

### รายการที่ Failed

รายการที่ crawl ไม่สำเร็จจะถูกบันทึกใน `output/failed/failed_records.json`:

```json
[
  {
    "record_id": "000123",
    "error": "Timeout",
    "timestamp": "2026-01-04T10:30:00"
  }
]
```

## ข้อควรระวัง

1. **Rate Limiting**: ใช้ delay 2-3 วินาที/request ห้ามลดลงเพื่อไม่กระทบบริการ
2. **Disk Space**: 630K+ files ต้องการพื้นที่ประมาณ 2-5GB
3. **Runtime**: การ crawl ทั้งหมดใช้เวลาประมาณ 18 วัน (ด้วย rate limit 2.5 วินาที)
4. **Network**: ควรรันบน server ที่มี connection เสถียร
5. **Parser Customization**: ต้องปรับแต่ง `src/parser.py` ตามโครงสร้าง HTML จริง

## Troubleshooting

### ปัญหา: การ crawl ช้ามาก

แก้ไข: ปรับ `rate_limit` ใน config.yaml (แต่ห้ามเร็วเกินไปจนกระทบบริการ)

### ปัญหา: Parser ไม่ได้ข้อมูล

แก้ไข:

1. รัน `python main.py --analyze` เพื่อดูโครงสร้างข้อมูล
2. ตรวจสอบ `sample_record.html`
3. ปรับแต่ง `src/parser.py` ให้เข้ากับโครงสร้างจริง

### ปัญหา: Connection errors

แก้ไข:

1. ตรวจสอบ network connection
2. เพิ่ม `timeout` และ `max_attempts` ใน config.yaml
3. ใช้ `--resume` เพื่อเริ่มต่อ

### ปัญหา: Out of disk space

แก้ไข: เคลียร์พื้นที่หรือใช้ disk ขนาดใหญ่กว่า (ต้องการ ~2-5GB)

## License

MIT License
