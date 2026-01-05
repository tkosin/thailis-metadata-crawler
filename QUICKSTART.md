# Quick Start Guide - TDC Crawler

## 🚀 เริ่มต้นใช้งาน

### รัน Full Crawler

```bash
source venv/bin/activate
python production_crawler.py
```

### Resume หลังหยุด (Ctrl+C)

```bash
python production_crawler.py --resume
```

## 📊 ตรวจสอบ Progress

### 1. ดู Log แบบ Real-time

```bash
tail -f logs/crawler_*.log
```

### 2. ดู Progress Summary

```bash
cat output/state/crawler_state.json | python -m json.tool
```

### 3. นับ JSON Files ที่สร้างแล้ว

```bash
ls output/metadata/*.json | wc -l
```

### 4. ดู Failed Records

```bash
cat output/failed/failed_records.json | python -m json.tool
```

## 📁 โครงสร้างไฟล์

```
output/
├── metadata/          # JSON files (0000001.json, 0000002.json, ...)
├── failed/           # รายการที่ crawl ไม่สำเร็จ
│   └── failed_records.json
└── state/            # Crawler state สำหรับ resume
    └── crawler_state.json

logs/
└── crawler_YYYYMMDD_HHMMSS.log  # Log files
```

## 🔍 ตรวจสอบ Crawler State

```bash
# ดู progress percentage
grep "Progress:" logs/crawler_*.log | tail -5

# ดู statistics
grep "Statistics" logs/crawler_*.log

# ดู errors
grep "ERROR" logs/crawler_*.log | tail -20
```

## ⏸️ หยุดและเริ่มต่อ

1. **หยุด**: กด `Ctrl+C` (จะบันทึก state อัตโนมัติ)
2. **เริ่มต่อ**: `python production_crawler.py --resume`

## 📈 ข้อมูลการ Crawl

- **จำนวนทั้งหมด**: 688,479 records
- **ความเร็ว**: ~6-7 วินาที/record
- **เวลาโดยประมาณ**: 450-480 ชั่วโมง (~19 วัน)
- **Rate Limiting**: 2-3 วินาที/request (ปลอดภัย)

## ⚠️ ข้อควรระวัง

1. **ต้อง Resume**: หากหยุดระหว่างทาง ใช้ `--resume` เพื่อเริ่มต่อ
2. **Disk Space**: ต้องการ ~2-5GB สำหรับ JSON files
3. **Network**: ควรรันบน server ที่มี internet เสถียร
4. **Headless Mode**: ปิดอยู่ (ประหยัด resources)

## 🛠️ Troubleshooting

### Crawler ช้าหรือค้าง

```bash
# ตรวจสอบ log ล่าสุด
tail -100 logs/crawler_*.log

# ตรวจสอบ browser process
ps aux | grep chrome
```

### Resume ไม่ทำงาน

```bash
# ตรวจสอบ state file
cat output/state/crawler_state.json

# ถ้า corrupt ให้ลบและเริ่มใหม่ (จะข้ามที่ทำเสร็จแล้ว)
mv output/state/crawler_state.json output/state/crawler_state.json.backup
python production_crawler.py
```

### Disk Full

```bash
# ตรวจสอบพื้นที่
df -h

# นับไฟล์
ls output/metadata/*.json | wc -l

# ดูขนาด
du -sh output/
```

## 📞 ตัวอย่างคำสั่งที่มีประโยชน์

```bash
# ดูไฟล์ล่าสุดที่สร้าง
ls -lt output/metadata/*.json | head -5

# ดู JSON sample
cat output/metadata/0177997.json | python -m json.tool

# นับ completed vs total
echo "Completed: $(ls output/metadata/*.json | wc -l) / 688479"

# ดู failed count
echo "Failed: $(cat output/failed/failed_records.json | grep -c 'record_id')"
```
