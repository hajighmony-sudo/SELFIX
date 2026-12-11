# راه‌اندازی سریع SELFIX

این راهنما برای اجرای واقعی نسخه فعلی مخزن است؛ ثبت یک قابلیت در مستندات به معنی فعال‌بودن آن نیست. وضعیت دقیق هر بخش در FEATURE_STATUS.md آمده است.

## ۱) پیش‌نیازها
- یک ربات ساخته‌شده با BotFather و توکن آن
- شناسه عددی تلگرام مالک (OWNER_ID)
- Docker و Docker Compose روی یک میزبان همیشه‌روشن
- برای سلف‌اکانت: API_ID و API_HASH برنامه تلگرام و یک کلید رمزنگاری نشست
- برای «پنل» در هر گفت‌وگوی حساب شخصی: فعال‌سازی Inline Mode هلپر در BotFather و HELPER_USERNAME

**نکته:** توکن ربات، API_HASH، کلید رمزنگاری، QR و Session را در چت، GitHub یا فایل عمومی قرار نده.

## ۲) پیکربندی امن
در پوشه پروژه، از فایل نمونه یک فایل محلی به نام .env بساز:

    cp .env.example .env

این موارد را در فایل محلی .env تکمیل کن:
- BOT_TOKEN: توکن BotFather
- OWNER_ID: شناسه عددی مالک
- HELPER_USERNAME: نام کاربری ربات بدون @
- API_ID و API_HASH: فقط برای کلاینت حساب شخصی MTProto
- SESSION_ENCRYPTION_KEY: کلید Fernet برای رمزگذاری نشست

برای تولید کلید نشست:

    python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

خروجی را مستقیماً در .env محلی قرار بده. این کلید را گم نکن؛ بدون آن نشست رمزگذاری‌شده قابل بازیابی نیست. فایل .env را commit نکن.

## ۳) اجرای ربات و سلف
    docker compose up -d --build
    docker compose logs -f helper selfbot

- سرویس helper ربات Bot API و پنل را اجرا می‌کند.
- سرویس selfbot منتظر نشست QR می‌ماند و پس از اتصال حساب، هسته Telethon را اجرا می‌کند.
- سرویس media-go اختیاری است؛ برای آن MEDIA_WORKER_TOKEN را تنظیم و با دستور زیر اجرا کن:
    docker compose --profile media-go up -d --build

## ۴) فعال‌سازی در تلگرام
1. در گفتگوی خصوصی هلپر، /start را بفرست. فقط OWNER_ID مجاز است.
2. برای اتصال حساب، /login یا دکمه «اتصال حساب با QR» را بزن.
3. QR را فقط با برنامه رسمی تلگرام از مسیر Settings → Devices → Link Desktop Device اسکن کن.
4. بعد از تأیید، سلف‌بات نشست را رمزگذاری و ذخیره می‌کند و سرویس selfbot آن را اجرا می‌کند.
5. برای بازکردن پنل در چت خصوصی هلپر، /panel را بزن.
6. برای بازکردن پنل در گفت‌وگوهای حساب شخصی، در BotFather برای هلپر Inline Mode را فعال کن و در سلف‌بات پیام «پنل» را ارسال کن. این قابلیت فقط زمانی کار می‌کند که Self Runtime متصل و فعال باشد.

QR موقت است. هیچ‌وقت کد ورود، رمز دومرحله‌ای یا Session را برای هلپر یا افراد دیگر ارسال نکن.

## ۵) بررسی وضعیت و خطا
    docker compose ps
    docker compose logs --tail=200 helper
    docker compose logs --tail=200 selfbot

- خطای BOT_TOKEN: توکن را در فایل محلی .env بررسی کن.
- عدم اجازه: OWNER_ID باید شناسه عددی حساب مالک باشد.
- QR ساخته نمی‌شود: API_ID، API_HASH و SESSION_ENCRYPTION_KEY را بررسی کن.
- پنل در چت حساب باز نمی‌شود: HELPER_USERNAME را بدون @ تنظیم و Inline Mode را در BotFather فعال کن.
- سلف پس از اتصال بالا نمی‌آید: لاگ selfbot و دسترسی volume مشترک داده را بررسی کن.

## ۶) توقف و پشتیبان‌گیری
    docker compose down

این فرمان volumeهای نشست و پایگاه داده را حذف نمی‌کند. از volumeهای selfix_data و selfix_sessions نسخه پشتیبان رمزگذاری‌شده و خصوصی تهیه کن. فقط در صورت قصد قطعی حذف تمام داده‌ها از دستور زیر استفاده کن:
    docker compose down -v

## ۷) Cloudflare یا Python Polling؛ یکی را انتخاب کن
مخزن دو مسیر جدا دارد:
- **نسخه کامل هلپر Python + سلف:** اجرای run_helper.py با polling و run_selfbot.py روی میزبان دائمی. این مسیر برای امکانات حساب شخصی لازم است.
- **نسخه Edge روی Cloudflare Worker:** ربات Bot API با webhook و امکانات محدود Worker. این مسیر به‌تنهایی Telethon یا سلف‌اکانت را اجرا نمی‌کند.

یک توکن ربات را هم‌زمان در حالت Telegram Webhook و long polling استفاده نکن؛ این دو روش دریافت Update با هم سازگار نیستند. اگر Worker را مستقر کردی، پیش از اجرای Python polling باید webhook را حذف کنی؛ اگر نسخه کامل Python را اجرا می‌کنی، webhook Worker را برای همان توکن ثبت نکن.

استقرار Cloudflare به Secretهای معتبر GitHub و دسترسی حساب Cloudflare نیاز دارد. CI/CD روی GitHub Actions میزبان دائمی Python نیست و به‌تنهایی سلف‌اکانت را ۲۴ساعته اجرا نمی‌کند.

## ۸) دامنه قابلیت‌ها
این مخزن شامل قابلیت‌های اجرایی و همچنین گزینه‌های در حال توسعه است. موارد وابسته به دسترسی مدیر، API بیرونی، سیاست‌های تلگرام یا مجوزهای حساب فقط در صورت فراهم‌بودن آن پیش‌نیازها کار می‌کنند. «فضول‌ها» جایگاه نمایشی است؛ نتیجه بازی‌های تلگرام تصادفی است؛ داده نرخ ارز بدون منبع معتبر نباید به‌عنوان قیمت زنده نمایش داده شود. جزئیات را در FEATURE_STATUS.md ببین.