"""
ربات هلپر - پنل شیشه‌ای VTR / Self1sazbot
"""
import asyncio
import logging
from telegram import Update
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, MessageHandler,
    ContextTypes, filters, ConversationHandler
)
from config.settings import settings
from helper.login import login_manager
from helper.keyboards import (
    main_menu, profile_menu, clock_menu, messaging_menu,
    security_menu, locks_menu, group_menu, media_menu, tools_menu,
    back_main, back_to
)
from database.db import init_db

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger(__name__)

PHONE, CODE, PASSWORD = range(3)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user.id != settings.OWNER_ID:
        await update.message.reply_text("⛔️ شما دسترسی ندارید.")
        return
    await update.message.reply_text(
        f"سلام {user.first_name} 👋\n\nبه **پنل سلف‌بات VTR** خوش اومدی.\nبرای لاگین سلف: /login",
        reply_markup=main_menu(),
        parse_mode="Markdown"
    )


async def panel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != settings.OWNER_ID:
        return
    await update.message.reply_text("🎛 **پنل اصلی سلف‌بات VTR**", reply_markup=main_menu(), parse_mode="Markdown")


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    if query.from_user.id != settings.OWNER_ID:
        await query.edit_message_text("⛔️ دسترسی ندارید.")
        return

    if data == "back_main":
        await query.edit_message_text("🎛 **پنل اصلی**", reply_markup=main_menu(), parse_mode="Markdown")
    elif data == "menu_profile":
        await query.edit_message_text("👤 **پروفایل**", reply_markup=profile_menu(), parse_mode="Markdown")
    elif data == "profile_clock":
        await query.edit_message_text("⏰ **ساعت زنده**", reply_markup=clock_menu(), parse_mode="Markdown")
    elif data.startswith("clock_"):
        msgs = {
            "on_name": ".ساعت روشن اسم",
            "on_bio": ".ساعت روشن بیو",
            "on_both": ".ساعت روشن هر دو",
            "off": ".ساعت خاموش",
        }
        await query.edit_message_text(
            "این دستور را در گفتگوی سلف‌بات ارسال کن:\n" + msgs.get(data.replace("clock_", ""), ".ساعت وضعیت"),
            reply_markup=clock_menu(),
        )
    elif data == "profile_name":
        await query.edit_message_text("✏️ دستور را در سلف‌بات بفرست:\n.اسم نام جدید", reply_markup=back_to("menu_profile"))
    elif data == "profile_bio":
        await query.edit_message_text("📝 دستور را در سلف‌بات بفرست:\n.بیو متن جدید", reply_markup=back_to("menu_profile"))
    elif data == "profile_photo":
        await query.edit_message_text("🎨 در سلف‌بات روی یک عکس ریپلای کن و دستور .لوگو را بفرست", reply_markup=back_to("menu_profile"))
    elif data == "profile_copy":
        await query.edit_message_text("🕵 دستور را در سلف‌بات بفرست:\n.کپی پروفایل @username یا ریپلای به پیام کاربر", reply_markup=back_to("menu_profile"))
    elif data == "menu_messaging":
        await query.edit_message_text("💬 **پیام‌رسانی**", reply_markup=messaging_menu(), parse_mode="Markdown")
    elif data == "msg_secretary":
        await query.edit_message_text("🧾 `/secretary on|off`\n`/secretary text ...`", reply_markup=back_to("menu_messaging"), parse_mode="Markdown")
    elif data == "msg_autoreply":
        await query.edit_message_text("💬 `/ar کلمه = جواب`\n`/arlist`", reply_markup=back_to("menu_messaging"), parse_mode="Markdown")
    elif data == "msg_autoseen":
        await query.edit_message_text("👁 `/seen on|off`", reply_markup=back_to("menu_messaging"), parse_mode="Markdown")
    elif data == "msg_online":
        await query.edit_message_text("🟢 `/online on|off`", reply_markup=back_to("menu_messaging"), parse_mode="Markdown")
    elif data == "msg_action":
        await query.edit_message_text("⚡ `/action typing|record_voice|none`", reply_markup=back_to("menu_messaging"), parse_mode="Markdown")
    elif data == "msg_textformat":
        await query.edit_message_text(
            "✍️ قالب‌بندی پیام‌های خروجی (ابتدا انتخاب کن):\n"
            ".فرمت بولد | ایتالیک | زیرخط | خطخورده | مونو | اسپویلر | عادی\n"
            "نمونه: .فرمت بولد\n"
            "برای بازگشت به حالت معمول: .فرمت عادی",
            reply_markup=back_to("menu_messaging"),
        )
    elif data == "menu_security":
        await query.edit_message_text("🛡 **امنیت**", reply_markup=security_menu(), parse_mode="Markdown")
    elif data == "sec_guard":
        await query.edit_message_text("🛡 در سلف‌بات: .نگهبان روشن یا .نگهبان خاموش", reply_markup=back_to("menu_security"))
    elif data == "sec_locks":
        await query.edit_message_text("🔒 **قفل‌ها**", reply_markup=locks_menu(), parse_mode="Markdown")
    elif data.startswith("lock_"):
        t = data.replace("lock_", "")
        await query.edit_message_text(
            f"برای فعال‌سازی: .قفل {t}\nبرای غیرفعال‌سازی: .باز {t}",
            reply_markup=locks_menu(),
        )
    elif data == "sec_block":
        await query.edit_message_text("⛔ ریپلای + `/block` یا `/unblock`", reply_markup=back_to("menu_security"), parse_mode="Markdown")
    elif data == "sec_silence":
        await query.edit_message_text("🔇 `/silence` (reply)\n`/silencelist`", reply_markup=back_to("menu_security"), parse_mode="Markdown")
    elif data == "sec_spy":
        await query.edit_message_text("👀 `/spy` (reply)\n`/spylist`", reply_markup=back_to("menu_security"), parse_mode="Markdown")
    elif data == "menu_group":
        await query.edit_message_text("👥 **گروه**", reply_markup=group_menu(), parse_mode="Markdown")
    elif data == "grp_tagadmins":
        await query.edit_message_text("🏷 دستور در سلف‌بات: .تگ ادمین", reply_markup=back_to("menu_group"))
    elif data == "grp_spam":
        await query.edit_message_text(
            "📢 ضداسپم فقط پیام‌های پشت‌سرهم را محدود می‌کند.\n"
            "فعال‌سازی: .ضد اسپم روشن 5 6\n"
            "خاموش‌سازی: .ضد اسپم خاموش",
            reply_markup=back_to("menu_group"),
        )
    elif data == "grp_filter":
        await query.edit_message_text(
            "🚫 افزودن کلمه: .فیلتر کلمه\n"
            "فهرست: .لیست فیلتر\n"
            "حذف با شناسه: .حذف فیلتر ID\n"
            "خاموش/روشن: .فیلتر خاموش / .فیلتر روشن",
            reply_markup=back_to("menu_group"),
        )
    elif data == "menu_media":
        await query.edit_message_text("📥 **رسانه**", reply_markup=media_menu(), parse_mode="Markdown")
    elif data == "media_dl_url":
        await query.edit_message_text("⬇️ `/dl https://...`", reply_markup=back_to("menu_media"), parse_mode="Markdown")
    elif data == "media_videonote":
        await query.edit_message_text("🎥 ریپلای + `ویدیو گرد`", reply_markup=back_to("menu_media"), parse_mode="Markdown")
    elif data == "menu_tools":
        await query.edit_message_text("🧰 **جعبه ابزار**", reply_markup=tools_menu(), parse_mode="Markdown")
    elif data == "tool_info":
        await query.edit_message_text("🆔 دستور در سلف‌بات: .آیدی", reply_markup=back_to("menu_tools"))
    elif data == "tool_ping":
        await query.edit_message_text("📶 دستور در سلف‌بات: .پینگ", reply_markup=back_to("menu_tools"))
    elif data == "tool_calc":
        await query.edit_message_text("🧮 دستور در سلف‌بات: .حساب 2+2", reply_markup=back_to("menu_tools"))
    elif data == "tool_translate":
        await query.edit_message_text("🌐 نمونه: .ترجمه en سلام", reply_markup=back_to("menu_tools"))
    elif data == "tool_currency":
        await query.edit_message_text("💵 دستور در سلف‌بات: .ارز (نرخ‌های فعلی نمونه‌ای هستند)", reply_markup=back_to("menu_tools"))
    elif data == "tool_dice":
        await query.edit_message_text("🎲 `/dice`", reply_markup=back_to("menu_tools"), parse_mode="Markdown")
    elif data == "tool_dart":
        await query.edit_message_text("🎯 `/dart`", reply_markup=back_to("menu_tools"), parse_mode="Markdown")
    elif data == "tool_basket":
        await query.edit_message_text("🏀 `/basket`", reply_markup=back_to("menu_tools"), parse_mode="Markdown")
    elif data == "tool_football":
        await query.edit_message_text("⚽ `/football`", reply_markup=back_to("menu_tools"), parse_mode="Markdown")
    elif data == "tool_bowling":
        await query.edit_message_text("🎳 `/bowling`", reply_markup=back_to("menu_tools"), parse_mode="Markdown")
    elif data == "self_status":
        session = await login_manager.get_session(query.from_user.id)
        status = "🟢 متصل" if session else "🔴 قطع / لاگین نشده"
        await query.edit_message_text(f"🔌 **وضعیت:** {status}\n\n/login", reply_markup=back_main(), parse_mode="Markdown")
    else:
        await query.edit_message_text("🚧 در حال توسعه...", reply_markup=back_main())


async def login_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != settings.OWNER_ID:
        await update.message.reply_text("⛔️ دسترسی ندارید.")
        return ConversationHandler.END
    await update.message.reply_text("📱 شماره تلفن را با کد کشور وارد کن\nمثال: `+989123456789`\n\n/cancel", parse_mode="Markdown")
    return PHONE


async def login_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    phone = update.message.text.strip()
    try:
        success, msg = await login_manager.start_login(update.effective_user.id, phone)
        await update.message.reply_text(msg)
        return CODE if success else ConversationHandler.END
    finally:
        try:
            await update.message.delete()
        except Exception:
            logger.debug("Could not delete phone message", exc_info=True)


async def login_code(update: Update, context: ContextTypes.DEFAULT_TYPE):
    code = update.message.text.strip().replace(" ", "").replace("-", "")
    try:
        success, msg, session_string = await login_manager.verify_code(update.effective_user.id, code)
        await update.message.reply_text(msg)
        if session_string:
            return ConversationHandler.END
        if "رمز" in msg or "2FA" in msg or "۲FA" in msg:
            return PASSWORD
        if "کد نادرست" in msg:
            return CODE
        await login_manager.cancel_login(update.effective_user.id)
        return ConversationHandler.END
    finally:
        try:
            await update.message.delete()
        except Exception:
            logger.debug("Could not delete code message", exc_info=True)


async def login_password(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        success, msg, session_string = await login_manager.verify_password(
            update.effective_user.id, update.message.text.strip()
        )
        await update.message.reply_text(msg)
        if success:
            return ConversationHandler.END
        if "رمز نادرست" in msg:
            return PASSWORD
        await login_manager.cancel_login(update.effective_user.id)
        return ConversationHandler.END
    finally:
        try:
            await update.message.delete()
        except Exception:
            logger.debug("Could not delete 2FA message", exc_info=True)


async def login_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await login_manager.cancel_login(update.effective_user.id)
    await update.message.reply_text("❌ لاگین لغو شد و اتصال موقت بسته شد.")
    return ConversationHandler.END


def main():
    application = Application.builder().token(settings.BOT_TOKEN).build()
    conv = ConversationHandler(
        entry_points=[CommandHandler("login", login_start)],
        states={
            PHONE: [MessageHandler(filters.TEXT & ~filters.COMMAND, login_phone)],
            CODE: [MessageHandler(filters.TEXT & ~filters.COMMAND, login_code)],
            PASSWORD: [MessageHandler(filters.TEXT & ~filters.COMMAND, login_password)],
        },
        fallbacks=[CommandHandler("cancel", login_cancel)],
    )
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("panel", panel_command))
    application.add_handler(conv)
    application.add_handler(CallbackQueryHandler(button_handler))
    logger.info("Helper Bot started...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    asyncio.run(init_db())
    main()
