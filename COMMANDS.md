# لیست کامل دستورات و پنل شیشه‌ای (VTR Style)

## پنل اصلی (دکمه‌های شیشه‌ای)

| دکمه | زیرمنو |
|------|---------|
| 👤 پروفایل | ساعت زنده • اسم • بیو • لوگو • کپی پروفایل |
| 💬 پیام‌رسانی | منشی • پاسخ خودکار • سین • ریکت • اکشن • فرمت متن • همیشه آنلاین |
| 🛡 امنیت | نگهبان چت • قفل‌ها • بلاک • سکوت • فضول‌ها |
| 👥 گروه | ضد اسپم • عضویت اجباری • فیلتر کلمات • تگ ادمین |
| 📥 رسانه | دانلود لینک • دانلود ریپلای • ویدیو گرد |
| 🧰 جعبه ابزار | اطلاعات • پینگ • حسابگر • ترجمه • ارز • تقلب بازی‌ها |

---

## دستورات متنی (در سلف)

### پروفایل
- `/clock on name|bio|both` — ساعت زنده
- `/clock off`
- `/setname اسم`
- `/setbio متن`
- `/copy @user` یا `/copy id`

### پیام‌رسانی
- `/secretary on|off`
- `/secretary text متن`
- `/secretary delay 10`
- `/ar کلمه = جواب`
- `/arlist` `/ardel id` `/arclear`
- `/seen on|off`
- `/react 😍` `/reactlist` `/reactdel id`
- `/action typing|record_voice|record_video|upload_photo|none`
- `/online on|off`
- `/format bold|italic|underline|spoiler|normal`

### امنیت
- `/guard on|off`
- `/lock link|username|photo|reply|sticker|gif|forward|pv on|off`
- `/block` `/unblock` (ریپلای)
- `/silence` `/unsilence` `/silencelist` `/silenceclear`
- `/spy` `/unspy` `/spylist` `/spyclear`

### گروه
- `/tagadmins`
- `/fword کلمه` `/fwordlist` `/fworddel id`

### رسانه
- `/dl https://...`
- `/dl` (ریپلای روی رسانه)
- `ویدیو گرد` یا `/videonote` (ریپلای روی ویدیو)

### جعبه ابزار
- `/id` `/info`
- `/ping`
- `/calc 2+2*5`
- `/tr متن` یا `/tr en متن`
- `/currency` `/arz`
- `/dice` `/dart` `/basket` `/football` `/bowling`
  (و نسخه فارسی: `/tاs` `/dاrt` ...)

### عمومی
- `پنل` یا `panel` — نمایش پنل
- در ربات هلپر: `/start` `/panel` `/login`

---

## لاگین (بدون API از کاربر)
1. ربات هلپر را اجرا کن
2. `/login`
3. شماره تلفن (+98...)
4. کد تایید تلگرام
5. اگر داشت → رمز ۲FA

سپس شبیه تلگرام وب / دستگاه‌های متصل ذخیره می‌شود.

---

## نکته
این پروژه **الهام‌گرفته** از سبک پنل و قابلیت‌های معروف سلف‌سازهای ایرانی (از جمله VTR) است و کد اختصاصی ربات تجاری را کپی نمی‌کند.
