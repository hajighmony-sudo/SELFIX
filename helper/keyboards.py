"""
کیبوردهای شیشه‌ای به سبک دقیق VTR / Self1sazbot
بخش باز = سبز با ▲ | بخش بسته = آبی با ▼
(رنگ دکمه توسط کلاینت تلگرام تعیین می‌شود — چیدن با ایموجی و چیدمان متن)
"""
from telegram import InlineKeyboardButton, InlineKeyboardMarkup


def _btn(text: str, data: str):
    return InlineKeyboardButton(text, callback_data=data)


def main_menu():
    """منوی اصلی — همه بخش‌ها بسته (آبی با ▼)"""
    return InlineKeyboardMarkup([
        [_btn("👤 پروفایل ▼", "menu_profile")],
        [_btn("💬 پیام‌رسانی ▼", "menu_messaging")],
        [_btn("🛡 امنیت و محافظت ▼", "menu_security")],
        [_btn("👥 گروه و کانال ▼", "menu_group")],
        [_btn("📥 رسانه و دانلود ▼", "menu_media")],
        [_btn("🧰 جعبه ابزار ▼", "menu_tools")],
        [_btn("🤖 هوش مصنوعی AI", "menu_ai")],
        [_btn("🧠 متخصص", "menu_specialist")],
        [_btn("🔌 اتصال حساب / وضعیت نشست", "self_status")],
        [_btn("💎 اختصاصی VTR ▼", "menu_vtr")],
        [_btn("🔙 بازگشت", "back_main")],
    ])


def profile_menu():
    """بخش پروفایل باز (سبز ▲) + زیردکمه‌ها"""
    return InlineKeyboardMarkup([
        [_btn("👤 پروفایل ▲", "menu_profile")],
        [
            _btn("🕰 ساعت", "profile_clock"),
            _btn("اسم", "profile_name"),
        ],
        [
            _btn("بیو", "profile_bio"),
            _btn("🎨 لوگو", "profile_photo"),
        ],
        [_btn("🕵 کپی پروفایل", "profile_copy")],
        [_btn("💬 پیام‌رسانی ▼", "menu_messaging")],
        [_btn("🛡 امنیت و محافظت ▼", "menu_security")],
        [_btn("👥 گروه و کانال ▼", "menu_group")],
        [_btn("📥 رسانه و دانلود ▼", "menu_media")],
        [_btn("🧰 جعبه ابزار ▼", "menu_tools")],
        [_btn("💎 اختصاصی VTR ▼", "menu_vtr")],
        [_btn("🔙 بازگشت", "back_main")],
    ])


def messaging_menu():
    return InlineKeyboardMarkup([
        [_btn("👤 پروفایل ▼", "menu_profile")],
        [_btn("💬 پیام‌رسانی ▲", "menu_messaging")],
        [
            _btn("💬 پاسخ خودکار", "msg_autoreply"),
            _btn("🧾 منشی", "msg_secretary"),
        ],
        [
            _btn("👁 سین خودکار", "msg_autoseen"),
            _btn("😍 ریکت", "msg_autoreact"),
        ],
        [
            _btn("⚡ اکشن", "msg_action"),
            _btn("✍️ حالت متن", "msg_textformat"),
        ],
        [_btn("انیمیشن", "msg_anim")],
        [_btn("🛡 امنیت و محافظت ▼", "menu_security")],
        [_btn("👥 گروه و کانال ▼", "menu_group")],
        [_btn("📥 رسانه و دانلود ▼", "menu_media")],
        [_btn("🧰 جعبه ابزار ▼", "menu_tools")],
        [_btn("💎 اختصاصی VTR ▼", "menu_vtr")],
        [_btn("🔙 بازگشت", "back_main")],
    ])


def security_menu():
    return InlineKeyboardMarkup([
        [_btn("👤 پروفایل ▼", "menu_profile")],
        [_btn("💬 پیام‌رسانی ▼", "menu_messaging")],
        [_btn("🛡 امنیت و محافظت ▲", "menu_security")],
        [
            _btn("🛡 نگهبان چت", "sec_guard"),
            _btn("🔐 هشدار ورود", "sec_antilogin"),
        ],
        [
            _btn("🔐 روشن‌کردن هشدار", "login_alert_on"),
            _btn("خاموش‌کردن هشدار", "login_alert_off"),
        ],
        [
            _btn("فضول‌ها", "sec_spy"),
            _btn("🤝 دوست و دشمن", "sec_friend"),
        ],
        [
            _btn("📋 فهرست دوستان", "panel_friends"),
            _btn("📋 فهرست دشمنان", "panel_enemies"),
        ],
        [
            _btn("🔒 قفل‌ها", "sec_locks"),
            _btn("🚫 بلاک", "sec_block"),
        ],
        [_btn("🔇 سکوت", "sec_silence")],
        [_btn("👥 گروه و کانال ▼", "menu_group")],
        [_btn("📥 رسانه و دانلود ▼", "menu_media")],
        [_btn("🧰 جعبه ابزار ▼", "menu_tools")],
        [_btn("💎 اختصاصی VTR ▼", "menu_vtr")],
        [_btn("🔙 بازگشت", "back_main")],
    ])


def group_menu():
    return InlineKeyboardMarkup([
        [_btn("👤 پروفایل ▼", "menu_profile")],
        [_btn("💬 پیام‌رسانی ▼", "menu_messaging")],
        [_btn("🛡 امنیت و محافظت ▼", "menu_security")],
        [_btn("👥 گروه و کانال ▲", "menu_group")],
        [
            _btn("📢 تبچی", "grp_tabchi"),
            _btn("📢 اسپم", "grp_spam"),
        ],
        [
            _btn("📌 عضویت اجباری", "grp_forcejoin"),
            _btn("🚫 فیلتر کلمات", "grp_filter"),
        ],
        [
            _btn("🏷 تگ", "grp_tagadmins"),
            _btn("🗑 حذف", "grp_del"),
        ],
        [_btn("📊 وضعیت گروه", "grp_status")],
        [_btn("💬 کامنت اول", "grp_firstcomment")],
        [_btn("📥 رسانه و دانلود ▼", "menu_media")],
        [_btn("🧰 جعبه ابزار ▼", "menu_tools")],
        [_btn("💎 اختصاصی VTR ▼", "menu_vtr")],
        [_btn("🔙 بازگشت", "back_main")],
    ])


def media_menu():
    return InlineKeyboardMarkup([
        [_btn("👤 پروفایل ▼", "menu_profile")],
        [_btn("💬 پیام‌رسانی ▼", "menu_messaging")],
        [_btn("🛡 امنیت و محافظت ▼", "menu_security")],
        [_btn("👥 گروه و کانال ▼", "menu_group")],
        [_btn("📥 رسانه و دانلود ▲", "menu_media")],
        [
            _btn("⬇️ دانلودر", "media_dl_url"),
            _btn("🎤 ویس", "media_voice"),
        ],
        [
            _btn("ویدیو گرد", "media_videonote"),
            _btn("📷 اسکرین", "media_screen"),
        ],
        [_btn("📝 محتوا", "media_content")],
        [_btn("🧰 جعبه ابزار ▼", "menu_tools")],
        [_btn("💎 اختصاصی VTR ▼", "menu_vtr")],
        [_btn("🔙 بازگشت", "back_main")],
    ])


def tools_menu():
    return InlineKeyboardMarkup([
        [_btn("👤 پروفایل ▼", "menu_profile")],
        [_btn("💬 پیام‌رسانی ▼", "menu_messaging")],
        [_btn("🛡 امنیت و محافظت ▼", "menu_security")],
        [_btn("👥 گروه و کانال ▼", "menu_group")],
        [_btn("📥 رسانه و دانلود ▼", "menu_media")],
        [_btn("🧰 جعبه ابزار ▲", "menu_tools")],
        [
            _btn("🔍 سرچ", "tool_search"),
            _btn("🌐 ترجمه", "tool_translate"),
        ],
        [
            _btn("📶 پینگ", "tool_ping"),
            _btn("📋 اطلاعات", "tool_info"),
        ],
        [
            _btn("👤 حسابگر", "tool_calc"),
            _btn("💵 ارز", "tool_currency"),
        ],
        [_btn("🌦 آب‌وهوا", "tool_weather")],
        [_btn("🎮 بازی‌های تلگرام", "tool_cheat")],
        [_btn("💎 اختصاصی VTR ▼", "menu_vtr")],
        [_btn("🔙 بازگشت", "back_main")],
    ])


def cheat_menu():
    """میانبر بازی‌های تصادفی تلگرام"""
    return InlineKeyboardMarkup([
        [_btn("🎮 بازی‌های تلگرام ▲", "tool_cheat")],
        [_btn("🏀 .بسکتبال / .basket", "cheat_basket")],
        [_btn("⚽ .فوتبال / .football", "cheat_football")],
        [_btn("🎳 .بولینگ / .bowling", "cheat_bowling")],
        [_btn("🎲 .تاس / .dice", "cheat_dice")],
        [_btn("🎯 .دارت / .dart", "cheat_dart")],
        [_btn("🔙 بازگشت", "menu_tools")],
    ])


def action_menu():
    """اکشن‌ها — همه خاموش با (X) مثل اسکرین VTR"""
    return InlineKeyboardMarkup([
        [
            _btn("(X) تایپ", "act_typing"),
            _btn("(X) ویس", "act_voice"),
        ],
        [
            _btn("(X) ویدیو گرد", "act_round"),
            _btn("(X) عکس", "act_photo"),
        ],
        [
            _btn("(X) ویدیو", "act_video"),
            _btn("(X) سند", "act_doc"),
        ],
        [
            _btn("(X) استیکر", "act_sticker"),
            _btn("(X) بازی", "act_game"),
        ],
        [_btn("(X) همیشه آنلاین", "act_online")],
        [_btn("🔙 بازگشت", "menu_messaging")],
    ])


def locks_menu():
    return InlineKeyboardMarkup([
        [
            _btn("(X off) : قفل لینک", "lock_link"),
            _btn("(X off) : قفل یوزرنیم", "lock_username"),
        ],
        [
            _btn("(X off) : قفل عکس", "lock_photo"),
            _btn("(X off) : قفل ریپلای", "lock_reply"),
        ],
        [
            _btn("(X off) : قفل استیکر", "lock_sticker"),
            _btn("(X off) : قفل گیف", "lock_gif"),
        ],
        [
            _btn("(X off) : قفل فوروارد", "lock_forward"),
            _btn("(X off) : قفل پیوی", "lock_pv"),
        ],
        [_btn("🔙 بازگشت", "menu_security")],
    ])


def clock_menu():
    return InlineKeyboardMarkup([
        [
            _btn("✅ اسم", "clock_on_name"),
            _btn("✅ بیو", "clock_on_bio"),
        ],
        [_btn("✅ اسم + بیو", "clock_on_both")],
        [_btn("⏹ خاموش کردن ساعت", "clock_off")],
        [_btn("🔙 بازگشت", "menu_profile")],
    ])


def back_main():
    return InlineKeyboardMarkup([[_btn("🔙 بازگشت به منو اصلی", "back_main")]])


def back_to(callback: str, text: str = "🔙 بازگشت"):
    return InlineKeyboardMarkup([[_btn(text, callback)]])



def ai_menu():
    """Optional AI provider selection; credentials are entered in the private helper chat."""
    return InlineKeyboardMarkup([
        [_btn("✨ Gemini", "ai_provider_gemini")],
        [_btn("🤖 ChatGPT", "ai_provider_chatgpt")],
        [_btn("🧠 DeepSeek", "ai_provider_deepseek")],
        [_btn("⚡ Grok", "ai_provider_grok")],
        [
            _btn("📊 وضعیت اتصال", "ai_status"),
            _btn("⏹ خاموش", "ai_disable"),
        ],
        [_btn("🔙 بازگشت", "back_main")],
    ])


def specialist_menu():
    """Specialist prompt presets backed by the configured AI provider."""
    return InlineKeyboardMarkup([
        [_btn("💻 متخصص برنامه‌نویسی", "specialist_programming")],
        [_btn("✍️ متخصص نویسندگی", "specialist_writing")],
        [_btn("🌐 متخصص ترجمه", "specialist_translation")],
        [_btn("📚 متخصص آموزشی", "specialist_study")],
        [_btn("🧩 متخصص عمومی", "specialist_general")],
        [_btn("🔙 بازگشت", "back_main")],
    ])
