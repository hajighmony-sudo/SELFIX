# SELFIX روی Cloudflare

این مخزن دو کاربرد جداگانه از Cloudflare دارد:

- `selfix-cloud-api`: ثبت heartbeat هسته Python و نگهداری وضعیت آن در D1.
- `selfix-telegram-bot`: دریافت Webhook ربات تلگرام، نمایش پنل و پاسخ به دستورات پایه بدون نیاز به پردازش دائمی Python.

هسته Python در صورت تنظیم `CLOUDFLARE_API_URL` و `CLOUDFLARE_API_TOKEN`، heartbeat کم‌حجم نسخه/وضعیت را به `selfix-cloud-api` می‌فرستد و دکمه «وضعیت Cloudflare» در پنل هلپر آخرین وضعیت را می‌خواند. این ارتباط هیچ نشست تلگرام، پیام، شماره تلفن یا اطلاعات پروفایل را ارسال نمی‌کند. مقدار `CLOUDFLARE_API_TOKEN` باید با Secret به نام `SELFIX_API_TOKEN` روی Worker یکسان باشد. هر دو مقدار فقط در Secret Store میزبان/Cloudflare نگهداری شوند.

## استقرار خودکار ربات تلگرام

فایل‌های Worker در `cloudflare/telegram/` قرار دارند. GitHub Actions پس از Push روی شاخه `enhance/selfff-stability` آن را روی پلن رایگان Cloudflare مستقر می‌کند و Webhook تلگرام را تنظیم می‌کند.

Secretهای موردنیاز در تنظیمات مخزن GitHub:

- `CLOUDFLARE_API_TOKEN`: توکن واقعی API کلادفلر (نه `SELFIX_API_TOKEN`) با دسترسی Account Settings: Read، Workers Scripts: Edit و D1: Edit برای همین حساب. توکن فعلی مخزن در اجرای CI با خطای Invalid access token رد شد؛ باید در GitHub جایگزین شود.
- `BOT_TOKEN`: توکن ربات تلگرام.
- `OWNER_ID`: شناسه عددی مالک ربات.

برای Webhook نیازی به Secret چهارم نیست؛ GitHub Actions در هر استقرار یک مقدار تصادفی می‌سازد، آن را به‌عنوان Secret در Worker قرار می‌دهد و همان مقدار را هنگام ثبت Webhook به تلگرام می‌دهد.

پس از موفقیت Workflow، این آدرس باید پاسخ سلامت بدهد:

`https://selfix-telegram-bot.b8z9mxe0ui2s.workers.dev/health`

در تلگرام به ربات `/start` یا `پنل` بفرست. دستورات پایه `/panel`، `/status` و `/help` نیز پشتیبانی می‌شوند. فقط مالک و فقط در گفتگوی خصوصی اجازه استفاده از پنل دارد.

## مرزهای فنی مهم

Cloudflare Worker می‌تواند ربات مبتنی بر Bot API را با Webhook اجرا کند؛ اما نمی‌تواند کلاینت Telethon را به‌صورت دائمی اجرا کند یا نشست حساب شخصی را نگه دارد. بنابراین تغییر پروفایل حساب شخصی، سین/ریکشن حساب، منشی حساب شخصی و ورود با شماره در این Worker فعال نیستند. این قابلیت‌ها به `API_ID`، `API_HASH`، نشست کاربر و یک میزبان سازگار با Python نیاز دارند. شماره تلفن جایگزین API_ID و API_HASH نیست.

انتخاب Gemini/ChatGPT/DeepSeek در پنل Edge در D1 ذخیره می‌شود؛ اتصال واقعی هر سرویس هنوز پیاده‌سازی نشده و باید جداگانه با Secretهای ارائه‌دهنده و محدودیت مصرف انجام شود. کلید API، کد ورود و رمز دومرحله‌ای را در پیام تلگرام ارسال نکن.

## داده‌ها و پلن رایگان

Worker از همان D1 با نام `selfix-cloud-db` استفاده می‌کند و شناسه Updateهای پردازش‌شده و انتخاب ارائه‌دهنده AI را نگه می‌دارد. توکن ربات و Secret وب‌هوک فقط در Secretهای Worker ذخیره می‌شوند، نه در کد مخزن.

محدودیت‌های پلن رایگان Cloudflare شامل سقف درخواست Worker و عملیات D1 است؛ عبور از سقف می‌تواند پردازش را تا بازنشانی سهمیه متوقف کند. GitHub Actions برای CI/CD و استقرار است، نه میزبانی دائمی Python.


## جلوگیری از تداخل Webhook و Polling
Webhook این Worker و اجرای Python با long polling دو روش جایگزین برای دریافت Updateهای یک Bot Token هستند؛ آن‌ها را هم‌زمان فعال نکن. اگر نسخه Edge را deploy می‌کنی، همان توکن نباید هم‌زمان در run_helper.py با polling اجرا شود. برای نسخه کامل شامل Self Runtime، از مسیر Python + میزبان دائمی استفاده کن و Webhook Worker را برای همان توکن ثبت نکن. همچنین این Worker Edge فقط قابلیت‌های پیاده‌سازی‌شده در فایل worker.js را ارائه می‌دهد و جایگزین همه handlerهای Python نیست.


## وضعیت یکپارچه با داشبورد Python
پنل Python/Telethon یک گزینه «وضعیت کامل سیستم» دارد. با تنظیم `CLOUDFLARE_API_URL` و `CLOUDFLARE_API_TOKEN`، این صفحه آخرین heartbeat ثبت‌شده در `selfix-cloud-api` را می‌خواند. داده ارسالی heartbeat فقط نسخه و وضعیت سرویس است؛ نشست‌ها، شناسه کاربر، پیام‌ها، شماره تلفن و تنظیمات خصوصی ارسال نمی‌شوند.

**نکته عملیاتی:** فایل‌های `cloudflare/telegram/**` با Push روی شاخه توسعه به‌صورت خودکار Deploy می‌شوند و Workflow آن‌ها webhook تلگرام را ثبت می‌کند. تا وقتی تصمیم نگرفته‌ای که همین Worker تنها گیرنده Updateهای Bot API باشد، این مسیر را تغییر نده؛ Python long polling و Cloudflare webhook برای یک توکن نباید هم‌زمان فعال باشند.
