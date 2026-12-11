"""
کیبوردهای شیشه‌ای حرفه‌ای به سبک VTR / Self1sazbot
"""
from telegram import InlineKeyboardButton, InlineKeyboardMarkup


def main_menu():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("👤 پروفایل", callback_data="menu_profile"),
            InlineKeyboardButton("💬 پیام‌رسانی", callback_data="menu_messaging"),
        ],
        [
            InlineKeyboardButton("🛡 امنیت", callback_data="menu_security"),
            InlineKeyboardButton("👥 گروه و کانال", callback_data="menu_group"),
        ],
        [
            InlineKeyboardButton("📥 رسانه", callback_data="menu_media"),
            InlineKeyboardButton("🧰 جعبه ابزار", callback_data="menu_tools"),
        ],
        [
            InlineKeyboardButton("💎 اختصاصی VTR", callback_data="menu_vtr"),
            InlineKeyboardButton("🔌 وضعیت سلف", callback_data="self_status"),
        ],
        [InlineKeyboardButton("⚙️ تنظیمات", callback_data="menu_settings")],
    ])


def profile_menu():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("⏰ ساعت زنده", callback_data="profile_clock"),
            InlineKeyboardButton("✏️ تغییر اسم", callback_data="profile_name"),
        ],
        [
            InlineKeyboardButton("📝 تغییر بیو", callback_data="profile_bio"),
            InlineKeyboardButton("🖼 تغییر لوگو", callback_data="profile_photo"),
        ],
        [InlineKeyboardButton("🕵 کپی پروفایل", callback_data="profile_copy")],
        [InlineKeyboardButton("🔙 بازگشت به منو", callback_data="back_main")],
    ])


def clock_menu():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ اسم", callback_data="clock_on_name"),
            InlineKeyboardButton("✅ بیو", callback_data="clock_on_bio"),
        ],
        [InlineKeyboardButton("✅ اسم + بیو", callback_data="clock_on_both")],
        [InlineKeyboardButton("⏹ خاموش کردن ساعت", callback_data="clock_off")],
        [InlineKeyboardButton("🔙 بازگشت", callback_data="menu_profile")],
    ])


def messaging_menu():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🧾 منشی", callback_data="msg_secretary"),
            InlineKeyboardButton("💬 پاسخ خودکار", callback_data="msg_autoreply"),
        ],
        [
            InlineKeyboardButton("👁 سین خودکار", callback_data="msg_autoseen"),
            InlineKeyboardButton("😍 ریکت خودکار", callback_data="msg_autoreact"),
        ],
        [
            InlineKeyboardButton("⚡ اکشن", callback_data="msg_action"),
            InlineKeyboardButton("✍️ حالت متن", callback_data="msg_textformat"),
        ],
        [InlineKeyboardButton("🟢 همیشه آنلاین", callback_data="msg_online")],
        [InlineKeyboardButton("🔙 بازگشت به منو", callback_data="back_main")],
    ])


def security_menu():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🛡 نگهبان چت", callback_data="sec_guard"),
            InlineKeyboardButton("🔒 قفل‌ها", callback_data="sec_locks"),
        ],
        [
            InlineKeyboardButton("⛔ بلاک", callback_data="sec_block"),
            InlineKeyboardButton("🔇 سکوت", callback_data="sec_silence"),
        ],
        [InlineKeyboardButton("👀 فضول‌ها", callback_data="sec_spy")],
        [InlineKeyboardButton("🔙 بازگشت به منو", callback_data="back_main")],
    ])


def locks_menu():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🔗 لینک", callback_data="lock_link"),
            InlineKeyboardButton("👤 یوزرنیم", callback_data="lock_username"),
        ],
        [
            InlineKeyboardButton("🖼 عکس", callback_data="lock_photo"),
            InlineKeyboardButton("↩️ ریپلای", callback_data="lock_reply"),
        ],
        [
            InlineKeyboardButton("🖼 استیکر", callback_data="lock_sticker"),
            InlineKeyboardButton("🎞 گیف", callback_data="lock_gif"),
        ],
        [
            InlineKeyboardButton("➡️ فوروارد", callback_data="lock_forward"),
            InlineKeyboardButton("📩 پیوی", callback_data="lock_pv"),
        ],
        [InlineKeyboardButton("🔙 بازگشت", callback_data="menu_security")],
    ])


def group_menu():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("📢 ضد اسپم", callback_data="grp_antispam"),
            InlineKeyboardButton("📌 عضویت اجباری", callback_data="grp_forcejoin"),
        ],
        [
            InlineKeyboardButton("🚫 فیلتر کلمات", callback_data="grp_filter"),
            InlineKeyboardButton("🏷 تگ ادمین‌ها", callback_data="grp_tagadmins"),
        ],
        [InlineKeyboardButton("🔙 بازگشت به منو", callback_data="back_main")],
    ])


def media_menu():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("⬇️ دانلود لینک", callback_data="media_dl_url"),
            InlineKeyboardButton("⬇️ دانلود ریپلای", callback_data="media_dl_reply"),
        ],
        [InlineKeyboardButton("🎥 ویدیو گرد", callback_data="media_videonote")],
        [InlineKeyboardButton("🔙 بازگشت به منو", callback_data="back_main")],
    ])


def tools_menu():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🆔 اطلاعات", callback_data="tool_info"),
            InlineKeyboardButton("📶 پینگ", callback_data="tool_ping"),
        ],
        [
            InlineKeyboardButton("🧮 ماشین‌حساب", callback_data="tool_calc"),
            InlineKeyboardButton("🌐 ترجمه", callback_data="tool_translate"),
        ],
        [InlineKeyboardButton("💵 ارز و طلا", callback_data="tool_currency")],
        [
            InlineKeyboardButton("🎲 تاس", callback_data="tool_dice"),
            InlineKeyboardButton("🎯 دارت", callback_data="tool_dart"),
        ],
        [
            InlineKeyboardButton("🏀 بسکتبال", callback_data="tool_basket"),
            InlineKeyboardButton("⚽ فوتبال", callback_data="tool_football"),
        ],
        [InlineKeyboardButton("🎳 بولینگ", callback_data="tool_bowling")],
        [InlineKeyboardButton("🔙 بازگشت به منو", callback_data="back_main")],
    ])


def back_main():
    return InlineKeyboardMarkup([[InlineKeyboardButton("🔙 بازگشت به منو اصلی", callback_data="back_main")]])


def back_to(callback: str, text: str = "🔙 بازگشت"):
    return InlineKeyboardMarkup([[InlineKeyboardButton(text, callback_data=callback)]])
