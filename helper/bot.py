"""
ربات هلپر - پنل شیشه‌ای VTR / Self1sazbot
"""
import asyncio
import logging
from telegram import Update
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, MessageHandler,
    ContextTypes, filters, ConversationHandler, ApplicationHandlerStop
)
from config.settings import settings
from helper.login import login_manager
from helper.keyboards import (
    main_menu, profile_menu, clock_menu, messaging_menu,
    security_menu, locks_menu, group_menu, media_menu, tools_menu,
    ai_menu, specialist_menu, back_main, back_to
)
from database.db import init_db
from services.ai import AIService, PROVIDERS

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
        msgs = {"on_name": "`/clock on name`", "on_bio": "`/clock on bio`", "on_both": "`/clock on both`", "off": "`/clock off`"}
        await query.edit_message_text(msgs.get(data.replace("clock_", ""), "OK"), reply_markup=clock_menu(), parse_mode="Markdown")
    elif data == "profile_name":
        await query.edit_message_text("✏️ `/setname اسم جدید`", reply_markup=back_to("menu_profile"), parse_mode="Markdown")
    elif data == "profile_bio":
        await query.edit_message_text("📝 `/setbio متن`", reply_markup=back_to("menu_profile"), parse_mode="Markdown")
    elif data == "profile_copy":
        await query.edit_message_text("🕵 `/copy @username`", reply_markup=back_to("menu_profile"), parse_mode="Markdown")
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
    elif data == "menu_security":
        await query.edit_message_text("🛡 **امنیت**", reply_markup=security_menu(), parse_mode="Markdown")
    elif data == "sec_guard":
        await query.edit_message_text("🛡 `/guard on|off`", reply_markup=back_to("menu_security"), parse_mode="Markdown")
    elif data == "sec_locks":
        await query.edit_message_text("🔒 **قفل‌ها**", reply_markup=locks_menu(), parse_mode="Markdown")
    elif data.startswith("lock_"):
        t = data.replace("lock_", "")
        await query.edit_message_text(f"`/lock {t} on|off`", reply_markup=locks_menu(), parse_mode="Markdown")
    elif data == "sec_block":
        await query.edit_message_text("⛔ ریپلای + `/block` یا `/unblock`", reply_markup=back_to("menu_security"), parse_mode="Markdown")
    elif data == "sec_silence":
        await query.edit_message_text("🔇 `/silence` (reply)\n`/silencelist`", reply_markup=back_to("menu_security"), parse_mode="Markdown")
    elif data == "sec_spy":
        await query.edit_message_text("👀 `/spy` (reply)\n`/spylist`", reply_markup=back_to("menu_security"), parse_mode="Markdown")
    elif data == "menu_group":
        await query.edit_message_text("👥 **گروه**", reply_markup=group_menu(), parse_mode="Markdown")
    elif data == "grp_tagadmins":
        await query.edit_message_text("🏷 `/tagadmins`", reply_markup=back_to("menu_group"), parse_mode="Markdown")
    elif data == "grp_filter":
        await query.edit_message_text("🚫 `/fword کلمه`", reply_markup=back_to("menu_group"), parse_mode="Markdown")
    elif data == "menu_media":
        await query.edit_message_text("📥 **رسانه**", reply_markup=media_menu(), parse_mode="Markdown")
    elif data == "media_dl_url":
        await query.edit_message_text("⬇️ `/dl https://...`", reply_markup=back_to("menu_media"), parse_mode="Markdown")
    elif data == "media_videonote":
        await query.edit_message_text("🎥 ریپلای + `ویدیو گرد`", reply_markup=back_to("menu_media"), parse_mode="Markdown")
    elif data == "menu_tools":
        await query.edit_message_text("🧰 **جعبه ابزار**", reply_markup=tools_menu(), parse_mode="Markdown")
    elif data == "tool_info":
        await query.edit_message_text("🆔 `/id` یا `/info`", reply_markup=back_to("menu_tools"), parse_mode="Markdown")
    elif data == "tool_ping":
        await query.edit_message_text("📶 `/ping`", reply_markup=back_to("menu_tools"), parse_mode="Markdown")
    elif data == "tool_calc":
        await query.edit_message_text("🧮 `/calc 2+2`", reply_markup=back_to("menu_tools"), parse_mode="Markdown")
    elif data == "tool_currency":
        await query.edit_message_text("💵 `/currency`", reply_markup=back_to("menu_tools"), parse_mode="Markdown")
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
    elif data == "menu_ai":
        await query.edit_message_text(
            "🤖 هوش مصنوعی\nیکی از ارائه‌دهنده‌ها را انتخاب کن:",
            reply_markup=ai_menu(),
            parse_mode=None,
        )
    elif data.startswith("ai_provider_"):
        provider = data.replace("ai_provider_", "", 1)
        if provider not in PROVIDERS:
            await query.edit_message_text("ارائه‌دهنده ناشناخته است.", reply_markup=back_main())
            return
        if await AIService.select_provider(settings.OWNER_ID, provider):
            context.user_data.pop("awaiting_ai_key_provider", None)
            await query.edit_message_text(
                f"✅ {AIService.provider_label(provider)} فعال شد.\n"
                "در هر گفت‌وگو بنویس: .هوش سلام",
                reply_markup=ai_menu(),
                parse_mode=None,
            )
        else:
            context.user_data["awaiting_ai_key_provider"] = provider
            await query.edit_message_text(
                f"🔑 کلید API مربوط به {AIService.provider_label(provider)} را همین‌جا بفرست.\n"
                "پیام کلید پس از دریافت حذف و در پایگاه داده رمزنگاری می‌شود.\n"
                "برای لغو: /cancelai\n"
                "قبل از ارسال، AI_ENCRYPTION_KEY را در فایل .env تنظیم کن.",
                reply_markup=back_to("menu_ai"),
                parse_mode=None,
            )
    elif data == "ai_status":
        await query.edit_message_text(
            await AIService.status(settings.OWNER_ID),
            reply_markup=back_to("menu_ai"),
            parse_mode=None,
        )
    elif data == "menu_specialist":
        await query.edit_message_text(
            "🧠 متخصص\nیک نقش را انتخاب کن؛ سپس دستور نمایش‌داده‌شده را در گفت‌وگوی دلخواه با سلف بفرست.",
            reply_markup=specialist_menu(),
            parse_mode=None,
        )
    elif data.startswith("specialist_"):
        mode = data.replace("specialist_", "", 1)
        examples = {
            "programming": ".متخصص برنامه‌نویسی <سؤال یا کد>",
            "translation": ".متخصص ترجمه <متن>",
            "writing": ".متخصص نویسندگی <موضوع>",
            "teacher": ".متخصص آموزشی <سؤال>",
            "analysis": ".متخصص تحلیل <متن>",
            "general": ".متخصص عمومی <سؤال>",
        }
        await query.edit_message_text(
            "برای استفاده در هر گروه یا پی‌وی این دستور را با سلف بفرست:\n"
            + examples.get(mode, ".متخصص <سؤال>"),
            reply_markup=back_to("menu_specialist"),
            parse_mode=None,
        )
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
    success, msg = await login_manager.start_login(update.effective_user.id, update.message.text.strip())
    await update.message.reply_text(msg)
    return CODE if success else ConversationHandler.END


async def login_code(update: Update, context: ContextTypes.DEFAULT_TYPE):
    code = update.message.text.strip().replace(" ", "").replace("-", "")
    success, msg, session_string = await login_manager.verify_code(update.effective_user.id, code)
    await update.message.reply_text(msg)
    if session_string:
        return ConversationHandler.END
    if "رمز" in msg or "2FA" in msg or "۲FA" in msg:
        return PASSWORD
    return ConversationHandler.END


async def login_password(update: Update, context: ContextTypes.DEFAULT_TYPE):
    success, msg, session_string = await login_manager.verify_password(update.effective_user.id, update.message.text.strip())
    await update.message.reply_text(msg)
    try:
        await update.message.delete()
    except Exception:
        pass
    return ConversationHandler.END


async def login_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("❌ لاگین لغو شد.")
    return ConversationHandler.END




async def ai_key_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Receive an owner-supplied key once, delete the message, then encrypt it."""
    if not update.effective_user or update.effective_user.id != settings.OWNER_ID:
        return
    provider = context.user_data.get("awaiting_ai_key_provider")
    if not provider or not update.message or not update.message.text:
        return

    api_key = update.message.text.strip()
    try:
        await update.message.delete()
    except Exception:
        logger.warning("Could not delete the API-key message from the helper chat.")

    try:
        await AIService.save_api_key(settings.OWNER_ID, provider, api_key)
    except Exception as exc:
        logger.warning("AI key storage failed for provider %s: %s", provider, exc)
        await update.effective_chat.send_message(
            f"❌ کلید ذخیره نشد: {str(exc)[:250]}\n"
            "پس از اصلاح تنظیمات، کلید را دوباره بفرست."
        )
        raise ApplicationHandlerStop

    context.user_data.pop("awaiting_ai_key_provider", None)
    await update.effective_chat.send_message(
        f"✅ کلید {AIService.provider_label(provider)} به‌صورت رمزنگاری‌شده ذخیره شد.\n"
        "برای آزمایش در هر چت بنویس: .هوش سلام\n"
        "در اولین درخواست، اعتبار API نیز بررسی می‌شود."
    )
    raise ApplicationHandlerStop


async def cancel_ai_key(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.pop("awaiting_ai_key_provider", None)
    if update.message:
        await update.message.reply_text("درخواست ثبت کلید API لغو شد.")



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
    application.add_handler(CommandHandler("cancelai", cancel_ai_key), group=-1)
    application.add_handler(
        MessageHandler(filters.ChatType.PRIVATE & filters.TEXT & ~filters.COMMAND, ai_key_input),
        group=-1,
    )
    application.add_handler(conv)
    application.add_handler(CallbackQueryHandler(button_handler))
    logger.info("Helper Bot started...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    asyncio.run(init_db())
    main()
