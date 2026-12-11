# tgself — هسته سلف با پنل شیشه‌ای VTR

این پوشه از فایل `tgself.zip` و اسکرین‌شات‌های واقعی VTR اضافه شده.

## دستورات
همه دستورات با **نقطه** شروع می‌شوند:
- `.بلاک` / `.block`
- `.منشی روشن` / `.secretary on`
- `.دانلود` / `.dl`
- ...

لیست کامل: [`COMMANDS.md`](../COMMANDS.md)

## ساختار
- `python/` — Telethon self + panel
- `go-downloader/` — دانلودر Go
- `worker/` — Cloudflare Worker (TypeScript)

## اجرا
```bash
cd python
pip install -r requirements.txt
cp ../.env.example .env   # API_ID / API_HASH / BOT_TOKEN
python main.py
```
