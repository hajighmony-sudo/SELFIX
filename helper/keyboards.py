"""
پنل شیشه‌ای SELFIX — تمام بخش‌های مدیریت از داخل هلپر
دکمه‌ها فقط به مسیرهایی متصل‌اند که handler دارند یا وضعیت محدودیتشان را صریح نشان می‌دهند.
"""
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup


def _btn(text: str, data: str):
    return InlineKeyboardButton(text, callback_data=data)


def _menu(rows):
    return InlineKeyboardMarkup(rows)


def main_menu():
    return _menu([
        [_btn("👤 پروفایل", "menu_profile"), _btn("💬 پیام‌رسانی", "menu_messaging")],
        [_btn("🛡 امنیت و محافظت", "menu_security"), _btn("👥 گروه و کانال", "menu_group")],
        [_btn("📥 رسانه و دانلود", "menu_media"), _btn("🧰 جعبه ابزار", "menu_tools")],
        [_btn("🤖 هوش مصنوعی", "menu_ai"), _btn("🧠 متخصص‌ها", "menu_specialist")],
        [_btn("🩺 وضعیت کامل سیستم", "system_status")],
        [_btn("☁️ وضعیت Cloudflare", "cloudflare_status")],
        [_btn("🔌 وضعیت و اتصال سلف", "self_status"), _btn("📱 دستگاه‌های فعال", "self_devices")],
        [_btn("🔗 اتصال حساب با QR", "self_connect_qr")],
        [_btn("📚 راهنما و وضعیت قابلیت‌ها", "panel_help")],
    ])


def _section_nav(open_key: str):
    sections = [
        ("👤 پروفایل", "menu_profile"), ("💬 پیام‌رسانی", "menu_messaging"),
        ("🛡 امنیت", "menu_security"), ("👥 گروه‌ها", "menu_group"),
        ("📥 رسانه", "menu_media"), ("🧰 ابزارها", "menu_tools"),
    ]
    rows = []
    for i in range(0, len(sections), 2):
        rows.append([_btn(label + (" ▲" if key == open_key else " ▼"), key)
                     for label, key in sections[i:i + 2]])
    return rows


def profile_menu():
    return _menu(
        [[_btn("👤 پروفایل ▲", "menu_profile")],
         [_btn("⏰ ساعت زنده", "profile_clock"), _btn("✏️ تغییر نام", "profile_name")],
         [_btn("📝 تغییر بیو", "profile_bio"), _btn("🎨 تغییر لوگو/عکس", "profile_photo")],
         [_btn("🕵️ کپی پروفایل", "profile_copy")],
         *_section_nav("menu_profile"),
         [_btn("🔙 منوی اصلی", "back_main")]]
    )


def messaging_menu():
    return _menu(
        [[_btn("💬 پیام‌رسانی ▲", "menu_messaging")],
         [_btn("🧾 منشی خودکار", "msg_secretary"), _btn("💬 پاسخ خودکار", "msg_autoreply")],
         [_btn("👁 سین خودکار", "msg_autoseen"), _btn("😍 ریکشن خودکار", "msg_autoreact")],
         [_btn("⚡ اکشن وضعیت", "msg_action"), _btn("🟢 همیشه آنلاین", "msg_online")],
         [_btn("✍️ قالب‌بندی متن", "msg_textformat"), _btn("✨ انیمیشن متن", "msg_anim")],
         *_section_nav("menu_messaging"),
         [_btn("🔙 منوی اصلی", "back_main")]]
    )


def security_menu():
    return _menu(
        [[_btn("🛡 امنیت و محافظت ▲", "menu_security")],
         [_btn("🛡 نگهبان چت", "sec_guard"), _btn("🔒 قفل‌های گفتگو", "sec_locks")],
         [_btn("⛔ بلاک / رفع بلاک", "sec_block"), _btn("🔇 فهرست سکوت", "sec_silence")],
         [_btn("🔐 هشدار ورود", "sec_antilogin"), _btn("👀 فضول‌ها (جایگاه)", "sec_spy")],
         [_btn("🤝 برچسب دوستان/دشمنان", "sec_friend")],
         [_btn("📋 دوستان", "panel_friends"), _btn("📋 دشمنان", "panel_enemies")],
         *_section_nav("menu_security"),
         [_btn("🔙 منوی اصلی", "back_main")]]
    )


def group_menu():
    return _menu(
        [[_btn("👥 گروه و کانال ▲", "menu_group")],
         [_btn("⚙️ انتخاب گروه و تنظیمات", "grp_status")],
         [_btn("📢 ضداسپم", "grp_spam"), _btn("🚫 فیلتر واژه", "grp_filter")],
         [_btn("📌 عضویت اجباری", "grp_forcejoin"), _btn("🏷 تگ مدیران", "grp_tagadmins")],
         *_section_nav("menu_group"),
         [_btn("🔙 منوی اصلی", "back_main")]]
    )


def media_menu():
    return _menu(
        [[_btn("📥 رسانه و دانلود ▲", "menu_media")],
         [_btn("⬇️ دانلود از لینک", "media_dl_url"), _btn("📎 دانلود با ریپلای", "media_dl_url")],
         [_btn("🎥 تبدیل ویدیو به ویدیوگرد", "media_videonote")],
         [_btn("🎯 انتخاب مقصد ارسال", "media_dl_url")],
         *_section_nav("menu_media"),
         [_btn("🔙 منوی اصلی", "back_main")]]
    )


def tools_menu():
    return _menu(
        [[_btn("🧰 جعبه ابزار ▲", "menu_tools")],
         [_btn("🆔 اطلاعات حساب/کاربر", "tool_info"), _btn("📶 پینگ", "tool_ping")],
         [_btn("🧮 ماشین‌حساب", "tool_calc"), _btn("🌐 ترجمه", "tool_translate")],
         [_btn("💵 ارز و طلا", "tool_currency"), _btn("🌦 آب‌وهوا", "tool_weather")],
         [_btn("🎲 بازی‌های تلگرام", "tool_cheat"), _btn("🧩 افزونه‌ها", "tool_extensions")],
         [_btn("🧰 ابزارهای متنی", "menu:texttools")],
         *_section_nav("menu_tools"),
         [_btn("🔙 منوی اصلی", "back_main")]]
    )


def cheat_menu():
    return _menu([
        [_btn("⚽ فوتبال", "cheat_football"), _btn("🏀 بسکتبال", "cheat_basket")],
        [_btn("🎳 بولینگ", "cheat_bowling"), _btn("🎲 تاس", "cheat_dice")],
        [_btn("🎯 دارت", "cheat_dart")],
        [_btn("🔙 بازگشت", "menu_tools")],
    ])


def action_menu():
    return _menu([
        [_btn("⌨️ تایپ", "act_typing"), _btn("🎙 ضبط ویس", "act_voice")],
        [_btn("🎥 ویدیوگرد", "act_round"), _btn("🖼 ارسال عکس", "act_photo")],
        [_btn("🎞 ارسال ویدیو", "act_video"), _btn("📄 ارسال سند", "act_doc")],
        [_btn("🎭 استیکر", "act_sticker"), _btn("🎮 بازی", "act_game")],
        [_btn("🟢 همیشه آنلاین", "act_online")],
        [_btn("⏹ لغو اکشن", "act_none")],
        [_btn("🔙 بازگشت", "menu_messaging")],
    ])


def locks_menu():
    return _menu([
        [_btn("🔗 لینک", "lock_link"), _btn("👤 یوزرنیم", "lock_username")],
        [_btn("🖼 عکس", "lock_photo"), _btn("↩️ ریپلای", "lock_reply")],
        [_btn("🎭 استیکر", "lock_sticker"), _btn("🎞 گیف", "lock_gif")],
        [_btn("↪️ فوروارد", "lock_forward"), _btn("✉️ پیوی", "lock_pv")],
        [_btn("🔙 بازگشت", "menu_security")],
    ])


def clock_menu():
    return _menu([
        [_btn("⏰ ساعت در نام", "clock_on_name"), _btn("⏰ ساعت در بیو", "clock_on_bio")],
        [_btn("⏰ ساعت در نام و بیو", "clock_on_both")],
        [_btn("🌍 تنظیم منطقه زمانی", "clock_timezone")],
        [_btn("🕒 ۲۴ ساعته", "clock_format_time"), _btn("⏱ همراه ثانیه", "clock_format_seconds")],
        [_btn("📅 تاریخ میلادی", "clock_format_date"), _btn("📆 تاریخ شمسی", "clock_format_jalali")],
        [_btn("📆 شمسی با ثانیه", "clock_format_jalali_seconds")],
        [_btn("⏹ خاموش‌کردن ساعت", "clock_off")],
        [_btn("🔙 بازگشت", "menu_profile")],
    ])


def back_main():
    return _menu([[_btn("🔙 منوی اصلی", "back_main")]])


def back_to(callback: str, text: str = "🔙 بازگشت"):
    return _menu([[_btn(text, callback)]])


def ai_menu():
    return _menu([
        [_btn("✨ Gemini", "ai_provider_gemini"), _btn("🤖 ChatGPT", "ai_provider_chatgpt")],
        [_btn("🧠 DeepSeek", "ai_provider_deepseek"), _btn("⚡ Grok", "ai_provider_grok")],
        [_btn("📊 وضعیت اتصال", "ai_status"), _btn("⏹ خاموش", "ai_disable")],
        [_btn("🔙 منوی اصلی", "back_main")],
    ])


def specialist_menu():
    return _menu([
        [_btn("💻 برنامه‌نویسی", "specialist_programming")],
        [_btn("✍️ نویسندگی", "specialist_writing")],
        [_btn("🌐 ترجمه", "specialist_translation")],
        [_btn("📚 آموزشی", "specialist_study")],
        [_btn("🧩 عمومی", "specialist_general")],
        [_btn("🔙 منوی اصلی", "back_main")],
    ])


def dashboard_menu(is_admin: bool = False):
    """Classic persistent Telegram reply-keyboard dashboard."""
    rows = [
        [KeyboardButton("🧩 پنل امکانات"), KeyboardButton("🔗 اتصال سلف")],
        [KeyboardButton("📊 وضعیت سلف"), KeyboardButton("🩺 وضعیت کامل سیستم")],
        [KeyboardButton("📚 راهنما")],
    ]
    if is_admin:
        rows.insert(0, [KeyboardButton("➕ افزودن"), KeyboardButton("👥 مدیریت کاربران")])
    return ReplyKeyboardMarkup(
        rows, resize_keyboard=True, is_persistent=True,
        input_field_placeholder="یک بخش از داشبورد را انتخاب کن…",
    )
