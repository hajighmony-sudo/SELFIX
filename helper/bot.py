"""
ربات هلپر - پنل شیشه‌ای SELFIX
"""
import asyncio
import io
import json
import logging
import re
import pytz
from telegram import Update, InlineQueryResultArticle, InputTextMessageContent, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, MessageHandler, InlineQueryHandler,
    ContextTypes, filters, ApplicationHandlerStop, TypeHandler
)
from config.settings import settings
from helper.login import login_manager
from helper.keyboards import (
    main_menu, dashboard_menu, profile_menu, clock_menu, messaging_menu,
    security_menu, locks_menu, group_menu, media_menu, tools_menu,
    action_menu, cheat_menu, back_main, back_to, ai_menu, specialist_menu
)
from sqlalchemy import select, delete
from database.db import init_db, AsyncSessionLocal
from database.models import (ContactLabel, LoginAlertSettings, GroupSettings, GroupAntiSpamConfig, FilteredWord, UserSettings, AutoReply, AutoReact, ActionStatus, AutomationSettings, ChatGuard, LockSettings, SelfbotTask, SilenceList, AuthorizedSelfbotUser, SessionData)
from services.groups import GroupsService
from services.ai import AIService, PROVIDERS
from services.tools import _safe_calculate, translate_text, current_weather_text
from services.text_tools import encode_base64, decode_base64, pretty_json, sha256_text, text_statistics
from services.runtime_control import is_runtime_enabled, set_runtime_enabled
from services.rates import RatesConfig, format_snapshot, get_rates
from services.extension_patterns import MAX_SELF_DESTRUCT_SECONDS
from services.utility import parse_duration
from services.cloudflare_sync import CloudflareSyncService

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger(__name__)
cloudflare_sync = CloudflareSyncService()


async def _cloudflare_post_init(application):
    if not cloudflare_sync.enabled:
        logger.info("Cloudflare heartbeat is disabled; local SELFIX remains independent")
        return
    application.bot_data["cloudflare_sync_task"] = asyncio.create_task(
        cloudflare_sync.run(), name="selfix-cloudflare-heartbeat"
    )


async def _cloudflare_post_shutdown(application):
    task = application.bot_data.pop("cloudflare_sync_task", None)
    if task is not None:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

async def _user_settings(user_id: int):
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(UserSettings).where(UserSettings.user_id == user_id))
        return result.scalar_one_or_none()


async def _set_user_flag(user_id: int, field: str, enabled: bool):
    allowed = {"secretary_enabled", "auto_seen_enabled", "always_online"}
    if field not in allowed:
        raise ValueError("تنظیم نامعتبر است")
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(UserSettings).where(UserSettings.user_id == user_id))
        setting = result.scalar_one_or_none()
        if setting is None:
            setting = UserSettings(user_id=user_id)
            session.add(setting)
        setattr(setting, field, enabled)
        await session.commit()


async def _set_automation_flag(user_id: int, field: str, enabled: bool):
    if field not in {"auto_reply_enabled", "auto_react_enabled"}:
        raise ValueError("تنظیم اتوماسیون نامعتبر است")
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(AutomationSettings).where(AutomationSettings.user_id == user_id))
        setting = result.scalar_one_or_none()
        if setting is None:
            setting = AutomationSettings(user_id=user_id)
            session.add(setting)
        setattr(setting, field, enabled)
        await session.commit()


async def _set_guard(user_id: int, enabled: bool):
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(ChatGuard).where(ChatGuard.user_id == user_id))
        guard = result.scalar_one_or_none()
        if guard is None:
            guard = ChatGuard(user_id=user_id)
            session.add(guard)
        guard.enabled = enabled
        await session.commit()


async def _set_lock(user_id: int, chat_id: int, lock_type: str, enabled: bool):
    allowed = {"link", "username", "photo", "reply", "sticker", "gif", "forward", "pv"}
    if lock_type not in allowed:
        raise ValueError("نوع قفل ناشناخته است")
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(LockSettings).where(
            LockSettings.user_id == user_id, LockSettings.chat_id == chat_id
        ))
        lock = result.scalar_one_or_none()
        if lock is None:
            lock = LockSettings(user_id=user_id, chat_id=chat_id)
            session.add(lock)
        setattr(lock, "lock_" + lock_type, enabled)
        await session.commit()


async def _ensure_group(user_id: int, chat_id: int):
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(GroupSettings).where(
            GroupSettings.user_id == user_id, GroupSettings.chat_id == chat_id
        ))
        group = result.scalar_one_or_none()
        if group is None:
            group = GroupSettings(user_id=user_id, chat_id=chat_id)
            session.add(group)
            await session.commit()
        return group


async def _set_group_flag(user_id: int, chat_id: int, field: str, enabled: bool):
    if field not in {"anti_spam", "word_filter", "force_join"}:
        raise ValueError("تنظیم گروه ناشناخته است")
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(GroupSettings).where(
            GroupSettings.user_id == user_id, GroupSettings.chat_id == chat_id
        ))
        group = result.scalar_one_or_none()
        if group is None:
            group = GroupSettings(user_id=user_id, chat_id=chat_id)
            session.add(group)
        setattr(group, field, enabled)
        if field == "anti_spam" and enabled:
            config_result = await session.execute(select(GroupAntiSpamConfig).where(
                GroupAntiSpamConfig.user_id == user_id,
                GroupAntiSpamConfig.chat_id == chat_id,
            ))
            config = config_result.scalar_one_or_none()
            if config is None:
                session.add(GroupAntiSpamConfig(
                    user_id=user_id, chat_id=chat_id,
                    max_messages=5, window_seconds=6,
                ))
        if field == "force_join" and not enabled:
            group.force_join_channel = None
        await session.commit()


async def _enqueue_selfbot_task(owner_id: int, chat_id: int, task_type: str, payload: dict):
    if task_type not in {"media_url_download", "media_message_link", "media_video_note_link", "profile_photo", "user_block", "user_unblock", "selfbot_command"}:
        raise ValueError("نوع کار پشتیبانی نمی‌شود")
    if task_type == "selfbot_command":
        command = str(payload.get("command", "")).strip()
        allowed_prefixes = (
            ".anim ", ".selfdestruct ", ".اسم ", ".بیو ", ".ساعت ",
            ".کپی پروفایل ", ".فوتبال", ".بسکتبال", ".بولینگ", ".تاس", ".دارت",
            ".تگ ادمین", ".آیدی", ".پینگ", ".وضعیت سلف",
        )
        if command != ".devices" and not command.startswith(allowed_prefixes):
            raise ValueError("فرمان سلف‌بات مجاز نیست")
    async with AsyncSessionLocal() as session:
        task = SelfbotTask(
            owner_id=owner_id,
            chat_id=chat_id,
            task_type=task_type,
            payload=json.dumps(payload, ensure_ascii=False),
            status="pending",
        )
        session.add(task)
        await session.commit()
        await session.refresh(task)
        return task.id


def _inline(rows):
    return InlineKeyboardMarkup(rows)




async def _contact_list_text(user_id: int, label: str) -> str:
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(ContactLabel).where(
            ContactLabel.user_id == user_id, ContactLabel.label == label
        ).order_by(ContactLabel.created_at.desc()).limit(50))
        items = result.scalars().all()
    title = "دوستان" if label == "friend" else "دشمنان"
    lines = [f"• {(item.target_name or 'بدون نام')} — {item.target_id}" for item in items]
    return f"🤝 فهرست {title} ({len(items)} مورد):\n" + ("\n".join(lines) if lines else "فهرست خالی است.")


async def _set_login_alerts(user_id: int, enabled: bool):
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(LoginAlertSettings).where(LoginAlertSettings.user_id == user_id))
        setting = result.scalar_one_or_none()
        if setting is None: session.add(LoginAlertSettings(user_id=user_id, enabled=enabled))
        else: setting.enabled = enabled
        await session.commit()


async def _login_alert_status(user_id: int) -> bool:
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(LoginAlertSettings).where(LoginAlertSettings.user_id == user_id))
        setting = result.scalar_one_or_none()
        return True if setting is None else bool(setting.enabled)


async def _system_status_text(user_id: int) -> str:
    """Build a truthful per-user health summary; never imply a process is online."""
    lines = ["🩺 وضعیت کامل SELFIX", ""]

    try:
        async with AsyncSessionLocal() as session:
            await session.execute(select(1))
        lines.append("🟢 دیتابیس: قابل دسترس")
    except Exception:
        logger.exception("SELFiX database health check failed")
        lines.append("🔴 دیتابیس: خطا در اتصال")

    try:
        stored_session = await login_manager.get_session(user_id)
        lines.append("🟢 نشست حساب: ثبت‌شده و قابل بازیابی" if stored_session else "⚪ نشست حساب: متصل نشده")
    except Exception:
        logger.exception("Could not inspect user session state")
        lines.append("🔴 نشست حساب: خواندن وضعیت ناموفق")

    try:
        enabled = await is_runtime_enabled(user_id)
        lines.append("🟢 کنترل اجرای سلف: روشن" if enabled else "⏸ کنترل اجرای سلف: خاموش")
    except Exception:
        logger.exception("Could not inspect user runtime state")
        lines.append("⚪ کنترل اجرای سلف: وضعیت نامشخص")

    try:
        ai_status = await AIService().status(user_id)
        providers = "، ".join(ai_status.get("configured", [])) or "هیچ ارائه‌دهنده‌ای تنظیم نشده"
        lines.append(f"🤖 هوش مصنوعی: {'روشن' if ai_status.get('enabled') else 'خاموش'} ({providers})")
    except Exception:
        logger.exception("Could not inspect AI configuration")
        lines.append("⚪ هوش مصنوعی: وضعیت نامشخص")

    if cloudflare_sync.enabled:
        try:
            cf = await cloudflare_sync.get_status()
            lines.append("🟢 Cloudflare: heartbeat دریافت شده" if cf["connected"] else "⚪ Cloudflare: heartbeat فعال نیست")
            lines.append(f"   آخرین دریافت: {cf['last_seen'] or 'نامشخص'} | نسخه: {cf['version']}")
        except Exception:
            logger.warning("Cloudflare status unavailable", exc_info=True)
            lines.append("🔴 Cloudflare: سرویس تنظیم شده اما پاسخ نمی‌دهد")
    else:
        lines.append("⚪ Cloudflare: تنظیم نشده (اختیاری)")

    media_ready = bool(settings.MEDIA_GO_URL and settings.MEDIA_GO_TOKEN)
    lines.append("🟢 پردازشگر ویدیو Go: تنظیم شده" if media_ready else "⚪ پردازشگر ویدیو Go: تنظیم نشده؛ FFmpeg محلی ممکن است استفاده شود")
    lines.extend(["", "نکته: «نشست ثبت‌شده» و «کنترل اجرا» به معنی آنلاین‌بودن لحظه‌ای فرایند سلف نیستند."]) 
    return "\n".join(lines)


# Access is granted per Telegram user ID. Only the configured owner can manage grants.
_AUTHORIZED_USER_IDS = {int(settings.OWNER_ID)}


async def _refresh_authorized_users():
    async with AsyncSessionLocal() as db:
        ids = (await db.execute(
            select(AuthorizedSelfbotUser.user_id).where(AuthorizedSelfbotUser.enabled.is_(True))
        )).scalars().all()
    _AUTHORIZED_USER_IDS.clear()
    _AUTHORIZED_USER_IDS.add(int(settings.OWNER_ID))
    _AUTHORIZED_USER_IDS.update(int(value) for value in ids)


def _is_owner(user_id):
    return user_id is not None and int(user_id) in _AUTHORIZED_USER_IDS


def _is_admin(user_id):
    return user_id is not None and int(user_id) == int(settings.OWNER_ID)


async def _dashboard_users_keyboard():
    async with AsyncSessionLocal() as db:
        users = (await db.execute(
            select(AuthorizedSelfbotUser).where(AuthorizedSelfbotUser.enabled.is_(True))
            .order_by(AuthorizedSelfbotUser.created_at.desc()).limit(40)
        )).scalars().all()
    rows = [[InlineKeyboardButton(
        f"❌ حذف دسترسی {item.user_id}", callback_data=f"admin:revoke:{item.user_id}"
    )] for item in users]
    rows.append([InlineKeyboardButton("🔙 بازگشت", callback_data="back_main")])
    return InlineKeyboardMarkup(rows)


async def dashboard_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user, message = update.effective_user, update.effective_message
    if not user or not message or not _is_owner(user.id):
        return
    value = (message.text or "").strip()
    if context.user_data.get("awaiting_authorized_user"):
        if value in {"لغو", "انصراف", "cancel"}:
            context.user_data.pop("awaiting_authorized_user", None)
            return await message.reply_text("عملیات افزودن کاربر لغو شد.", reply_markup=dashboard_menu(is_admin=True))
        if not _is_admin(user.id):
            context.user_data.pop("awaiting_authorized_user", None)
            return
        if not re.fullmatch(r"[1-9][0-9]{4,19}", value):
            await message.reply_text("شناسه عددی معتبر تلگرام را بفرست؛ فقط عدد، بدون @.")
            return
        target_id = int(value)
        if target_id == int(settings.OWNER_ID):
            context.user_data.pop("awaiting_authorized_user", None)
            return await message.reply_text("مدیر اصلی از قبل دسترسی کامل دارد.")
        async with AsyncSessionLocal() as db:
            row = await db.get(AuthorizedSelfbotUser, target_id)
            if row is None:
                db.add(AuthorizedSelfbotUser(user_id=target_id, granted_by=int(settings.OWNER_ID), enabled=True))
            else:
                row.granted_by, row.enabled = int(settings.OWNER_ID), True
            await db.commit()
        await _refresh_authorized_users()
        context.user_data.pop("awaiting_authorized_user", None)
        return await message.reply_text(
            f"✅ دسترسی ساخت سلف شخصی برای {target_id} فعال شد. کاربر باید /start بزند و حساب خودش را با QR رسمی متصل کند.",
            reply_markup=dashboard_menu(is_admin=True),
        )
    if value in {"➕ افزودن", "➕ افزودن کاربر"}:
        if not _is_admin(user.id):
            return await message.reply_text("⛔ فقط مدیر اصلی مجاز است.")
        context.user_data["awaiting_authorized_user"] = True
        return await message.reply_text(
            "آیدی عددی تلگرام کاربر را بفرست؛ فقط شناسه عددی، نه نام کاربری.\n"
            "با ارسال «لغو» این عملیات متوقف می‌شود. پس از ثبت، کاربر فقط سلف و تنظیمات حساب خودش را خواهد داشت."
        )
    if value == "👥 مدیریت کاربران":
        if not _is_admin(user.id):
            return await message.reply_text("⛔ فقط مدیر اصلی مجاز است.")
        return await message.reply_text("کاربران دارای مجوز:", reply_markup=await _dashboard_users_keyboard())
    if value == "🧩 پنل امکانات":
        return await message.reply_text("پنل امکانات حساب شخصی خودت:", reply_markup=main_menu())
    if value == "🔗 اتصال سلف":
        ok, info, qr_image = await login_manager.start_qr_login(user.id)
        if not ok or qr_image is None:
            return await message.reply_text("❌ " + info)
        await message.reply_photo(photo=qr_image, caption=info)
        asyncio.create_task(_complete_qr_login(user.id, context.bot))
        return
    if value == "📊 وضعیت سلف":
        active = await login_manager.get_session(user.id)
        if not active:
            return await message.reply_text(
                "⚪ هنوز نشست حساب شخصی ثبت نشده است؛ ابتدا «🔗 اتصال سلف» را انجام بده.",
                reply_markup=dashboard_menu(is_admin=_is_admin(user.id)),
            )
        enabled = await is_runtime_enabled(user.id)
        if not enabled:
            return await message.reply_text(
                "⏸ اجرای سلف این حساب خاموش است. برای روشن‌کردن، /start را در گفتگوی خصوصی هلپر بفرست.",
                reply_markup=dashboard_menu(is_admin=_is_admin(user.id)),
            )
        task_id = await _enqueue_selfbot_task(
            user.id, user.id, "selfbot_command", {"command": ".وضعیت سلف"}
        )
        return await message.reply_text(
            f"درخواست گزارش زنده ثبت شد (شناسه کار: {task_id}). نتیجه از خود حساب تلگرام در Saved Messages نمایش داده می‌شود.",
            reply_markup=dashboard_menu(is_admin=_is_admin(user.id)),
        )
    if value == "🩺 وضعیت کامل سیستم":
        return await message.reply_text(
            await _system_status_text(user.id),
            reply_markup=dashboard_menu(is_admin=_is_admin(user.id)),
        )
    if value == "📚 راهنما":
        return await message.reply_text(
            "هر کاربر تنظیمات و نشست مستقل دارد. اتصال فقط با QR رسمی تلگرام انجام می‌شود؛ کد ورود و رمز دومرحله‌ای را در ربات نفرست.",
            reply_markup=dashboard_menu(is_admin=_is_admin(user.id)),
        )

async def runtime_gate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """While globally disabled, accept only the owner's /start and .خاموشی."""
    if await is_runtime_enabled():
        return
    user = update.effective_user
    if user is None or not _is_admin(user.id):
        raise ApplicationHandlerStop

    message = update.effective_message
    raw = (message.text or "").strip() if message else ""
    if re.fullmatch(r"/start(?:@[A-Za-z0-9_]+)?(?:\s+.*)?", raw, re.I) or raw == ".خاموشی":
        return

    if update.callback_query:
        await update.callback_query.answer("سیستم در حالت خاموشی است؛ برای روشن‌کردن /start را بفرست.", show_alert=True)
    elif update.inline_query:
        await update.inline_query.answer([], cache_time=0, is_personal=True)
    elif message:
        await message.reply_text("⛔️ سیستم خاموش است. برای راه‌اندازی مجدد فقط /start را در گفتگوی خصوصی ربات بفرست.")
    raise ApplicationHandlerStop


async def shutdown_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_admin(update.effective_user.id):
        return
    await set_runtime_enabled(False)
    await update.effective_message.reply_text(
        "⛔️ خاموشی سراسری فعال شد. ربات و سلف متوقف شدند. برای روشن‌کردن، /start را همین‌جا بفرست."
    )


async def inline_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Expose the same owner-only helper panel through Telegram inline mode."""
    query = update.inline_query
    if query is None or not _is_owner(query.from_user.id):
        if query is not None:
            await query.answer([], cache_time=0, is_personal=True)
        return
    requested = (query.query or "").strip().lower()
    if requested not in {"", "panel", "/panel", "پنل"}:
        await query.answer([], cache_time=0, is_personal=True)
        return
    result = InlineQueryResultArticle(
        id="selfix-owner-panel",
        title="🎛 SELFIX | پنل مدیریت",
        description="ارسال پنل اصلی در همین گفتگو",
        input_message_content=InputTextMessageContent(
            "🎛 پنل مدیریت SELFIX\nیک بخش را انتخاب کن."
        ),
        reply_markup=main_menu(),
    )
    await query.answer([result], cache_time=0, is_personal=True)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not _is_owner(user.id):
        await update.message.reply_text("⛔️ دسترسی ساخت سلف برای شما فعال نیست. از مدیر ربات درخواست دسترسی کن.")
        return
    if update.effective_chat.type != "private":
        await update.message.reply_text("داشبورد و اتصال حساب فقط در گفتگوی خصوصی ربات انجام می‌شود.")
        return
    # Each authorized Telegram user controls only their own selfbot runtime.
    await set_runtime_enabled(True, user.id)
    # The primary owner may also release the global emergency stop.
    if _is_admin(user.id):
        await set_runtime_enabled(True)
    await update.message.reply_text(
        f"سلام {user.first_name} 👋\n\nبه داشبورد SELFIX خوش آمدی. این ربات پنل مدیریت سلف شخصی توست؛ نشست، تنظیمات، دستورات و داده‌های هر حساب کاملاً جدا نگهداری می‌شود.",
        reply_markup=dashboard_menu(is_admin=_is_admin(user.id)),
    )

async def panel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_owner(update.effective_user.id):
        return
    await update.message.reply_text("🎛 داشبورد SELFIX | مدیریت سلف شخصی", reply_markup=dashboard_menu(is_admin=_is_admin(update.effective_user.id)))


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_owner(update.effective_user.id):
        return
    guide = (
        "📚 **راهنمای دستورات فعال سلف‌بات**\n\n"
        "👤 **پروفایل**\n"
        "• .اسم نام جدید | .بیو متن جدید\n"
        "• ریپلای عکس + .لوگو\n"
        "• .کپی پروفایل @username یا ریپلای\n"
        "• .ساعت روشن اسم/بیو/هر دو | .ساعت خاموش\n"
        "• .ساعت فرمت ساعت/ثانیه/تاریخ/شمسی/شمسی‌کامل | .ساعت وضعیت\n\n"
        "💬 **پیام‌رسانی**\n"
        "• .منشی روشن/خاموش | .متن منشی متن | .تایم منشی 10\n"
        "• .پاسخ کلمه = جواب | .لیست پاسخ | .حذف پاسخ ID\n"
        "• .نوع پاسخ شامل/دقیق/ابتدا | .پاسخ روشن/خاموش | .پاکسازی پاسخ\n"
        "• .سین روشن/خاموش | .آنلاین روشن/خاموش\n"
        "• .ریکشن روشن/خاموش | .ریکشن ایموجی 🔥 | .ریکشن لیست\n"
        "• .ریکشن حذف ID | .ریکشن پاکسازی | .اکشن تایپ/ویس/گرد/عکس/ویدیو/سند/استیکر/خاموش\n"
        "• .فرمت بولد/ایتالیک/زیرخط/خطخورده/مونو/کد/اسپویلر/عادی\n\n"
        "🛡 **امنیت**\n"
        "• .نگهبان روشن/خاموش | .قفل نوع | .باز نوع\n"
        "• ریپلای + .بلاک یا .آنبلاک\n"
        "• ریپلای + .سکوت یا .حذف سکوت | .لیست سکوت | .پاکسازی سکوت\n\n"
        "👥 **گروه**\n"
        "• .ضد اسپم روشن 5 6 | .ضد اسپم خاموش\n"
        "• .فیلتر کلمه | .لیست فیلتر | .حذف فیلتر ID\n"
        "• .فیلتر روشن/خاموش | .پاکسازی فیلتر | .تگ ادمین\n\n"
        "📥 **رسانه و ابزار**\n"
        "• .دانلود https://... یا ریپلای + .دانلود | ریپلای + .ویدیو گرد | ریپلای + .مشخصات رسانه\n"
        "• .آیدی | .پینگ | .حساب 2+2 | .ترجمه en سلام | .ارز | .هوا Tehran\n"
        "• .تاریخ | .زمان Europe/Paris | .عدد تصادفی 1-100 | .حافظه\n"
        "• .تایمر استراحت ۲۵دقیقه | .تایمرها | .حذف تایمر استراحت | .پاکسازی تایمرها\n"
        "• .کیوآر متن | .بیس64 رمزگذاری متن | .بیس64 رمزگشایی رشته | .هش متن | .آمار متن | .جیسون\n"
        "• .دستگاه‌ها | .انیمیشن تایپ متن | .انیمیشن کلمه متن | .انیمیشن چشمک متن | .خودحذف ۳۰ثانیه متن\n\n"
        "🤖 AI: از پنل بخش هوش مصنوعی را باز کن؛ سپس در سلف‌بات .هوش متن درخواست را بفرست.\n"
        "🧠 متخصص: .متخصص برنامه‌نویسی درخواست یا .متخصص ترجمه متن و زبان مقصد\n"
        "هلپر فارسی: شروع، پنل، راهنما، ورود، لغو، دوستان، دشمنان؛ برچسب دوست/دشمن شناسه، حذف برچسب شناسه، هشدار ورود روشن/خاموش/وضعیت\n"
        "مدیریت گروه فارسی: وضعیت گروه شناسه، ضداسپم شناسه روشن/خاموش، فیلتر واژه شناسه روشن/خاموش، عضویت اجباری شناسه روشن @channel، مدیریت واژه شناسه فهرست/افزودن/حذف/پاکسازی\n"
        "برای فهرست کامل‌تر: فایل COMMANDS.md\n"
        "⛔️ خاموشی کامل: .خاموشی | راه‌اندازی دوباره: /start در گفتگوی خصوصی ربات هلپر\\n"
        "نکته: مواردی که پنل با برچسب «در حال توسعه» نشان می‌دهد هنوز اجرا نمی‌شوند."
    )
    await update.message.reply_text(guide, parse_mode="Markdown")



async def _handle_panel_input(update: Update, context: ContextTypes.DEFAULT_TYPE, pending: dict):
    message = update.effective_message
    owner_id = update.effective_user.id
    value = (message.text or "").strip()
    kind = pending.get("kind")
    chat_id = int(pending.get("chat_id") or owner_id)
    try:
        if kind == "profile_copy":
            target = value.strip()
            if not re.fullmatch(r"(?:@?[A-Za-z0-9_]{5,32}|[0-9]{5,20})", target):
                raise ValueError("یوزرنیم یا شناسه عددی معتبر وارد کن")
            task = await _enqueue_selfbot_task(
                owner_id, owner_id, "selfbot_command",
                {"command": ".کپی پروفایل " + target},
            )
            answer = f"درخواست کپی پروفایل ثبت شد (شناسه کار: {task})."
        elif kind in {"profile_name", "profile_bio"}:
            limit = 64 if kind == "profile_name" else 70
            if not value or len(value) > limit:
                raise ValueError(f"متن باید بین ۱ تا {limit} نویسه باشد")
            command = (".اسم " if kind == "profile_name" else ".بیو ") + value
            task = await _enqueue_selfbot_task(
                owner_id, owner_id, "selfbot_command", {"command": command}
            )
            answer = f"درخواست تغییر پروفایل ثبت شد (شناسه کار: {task})."
        elif kind == "profile_timezone":
            try:
                timezone_name = pytz.timezone(value).zone
            except Exception as exc:
                raise ValueError("منطقه زمانی معتبر نیست؛ نمونه: Europe/Paris یا Asia/Tehran") from exc
            async with AsyncSessionLocal() as session:
                result = await session.execute(select(UserSettings).where(UserSettings.user_id == owner_id))
                setting = result.scalar_one_or_none()
                if setting is None:
                    setting = UserSettings(user_id=owner_id)
                    session.add(setting)
                setting.timezone = timezone_name
                await session.commit()
            answer = f"منطقه زمانی ساعت زنده روی {timezone_name} تنظیم شد."
        elif kind == "secretary_text":
            if not value or len(value) > 2000:
                raise ValueError("متن باید بین ۱ تا ۲۰۰۰ نویسه باشد")
            async with AsyncSessionLocal() as session:
                result = await session.execute(select(UserSettings).where(UserSettings.user_id == owner_id))
                setting = result.scalar_one_or_none()
                if setting is None:
                    setting = UserSettings(user_id=owner_id)
                    session.add(setting)
                setting.secretary_text = value
                await session.commit()
            answer = "متن منشی ذخیره شد."
        elif kind == "secretary_delay":
            delay = int(value)
            if not 0 <= delay <= 300:
                raise ValueError("تأخیر باید بین ۰ تا ۳۰۰ ثانیه باشد")
            async with AsyncSessionLocal() as session:
                result = await session.execute(select(UserSettings).where(UserSettings.user_id == owner_id))
                setting = result.scalar_one_or_none()
                if setting is None:
                    setting = UserSettings(user_id=owner_id)
                    session.add(setting)
                setting.secretary_delay = delay
                await session.commit()
            answer = "تأخیر منشی ذخیره شد."
        elif kind == "auto_reply":
            if "=" not in value:
                raise ValueError("قالب درست: کلمه = پاسخ")
            keyword, response = (part.strip() for part in value.split("=", 1))
            if not keyword or not response or len(keyword) > 255 or len(response) > 4096:
                raise ValueError("کلمه یا پاسخ خالی یا بیش از حد طولانی است")
            async with AsyncSessionLocal() as session:
                result = await session.execute(select(AutoReply).where(AutoReply.user_id == owner_id))
                item = next((x for x in result.scalars().all() if x.keyword.casefold() == keyword.casefold()), None)
                if item is None:
                    session.add(AutoReply(user_id=owner_id, keyword=keyword, reply_text=response, match_type="contains", enabled=True))
                else:
                    item.reply_text = response
                    item.enabled = True
                await session.commit()
            answer = "پاسخ خودکار ذخیره شد."
        elif kind == "react_emoji":
            if not value or len(value) > 50:
                raise ValueError("ایموجی معتبر وارد کن")
            async with AsyncSessionLocal() as session:
                result = await session.execute(select(AutoReact).where(AutoReact.user_id == owner_id, AutoReact.emoji == value))
                item = result.scalar_one_or_none()
                if item is None:
                    session.add(AutoReact(user_id=owner_id, emoji=value, enabled=True))
                else:
                    item.enabled = True
                await session.commit()
            answer = "ایموجی واکنش ذخیره شد."
        elif kind == "group_add":
            try:
                target_chat_id = int(value)
            except ValueError as exc:
                raise ValueError("شناسه عددی گروه را وارد کن؛ معمولاً با ‎-100‎ شروع می‌شود.") from exc
            if target_chat_id >= 0 or len(str(abs(target_chat_id))) < 5:
                raise ValueError("شناسه گروه باید شناسه عددی منفی معتبر باشد.")
            async with AsyncSessionLocal() as session:
                existing = await session.execute(select(GroupSettings).where(
                    GroupSettings.user_id == owner_id, GroupSettings.chat_id == target_chat_id
                ))
                if existing.scalar_one_or_none() is None:
                    session.add(GroupSettings(user_id=owner_id, chat_id=target_chat_id))
                    await session.commit()
            answer = f"گروه {target_chat_id} به فهرست پنل اضافه شد. برای اجرای کنترل‌ها، حساب سلف باید عضو گروه و دارای مجوزهای لازم باشد."
        elif kind == "group_filter_word":
            if not value or len(value) > 100:
                raise ValueError("واژه باید بین ۱ تا ۱۰۰ نویسه باشد")
            async with AsyncSessionLocal() as session:
                result = await session.execute(select(FilteredWord).where(
                    FilteredWord.user_id == owner_id, FilteredWord.chat_id == chat_id,
                    FilteredWord.word == value.casefold()
                ))
                if result.scalar_one_or_none() is None:
                    session.add(FilteredWord(user_id=owner_id, chat_id=chat_id, word=value.casefold()))
                await session.commit()
            answer = "واژه به فیلتر گروه اضافه شد."
        elif kind == "group_spam_limits":
            parts = value.split()
            if len(parts) != 2:
                raise ValueError("قالب درست: تعداد پیام و بازه ثانیه؛ نمونه ۵ ۶")
            count, window = int(parts[0]), int(parts[1])
            if not 2 <= count <= 20 or not 2 <= window <= 60:
                raise ValueError("تعداد پیام باید ۲ تا ۲۰ و بازه ۲ تا ۶۰ ثانیه باشد")
            async with AsyncSessionLocal() as session:
                result = await session.execute(select(GroupAntiSpamConfig).where(
                    GroupAntiSpamConfig.user_id == owner_id, GroupAntiSpamConfig.chat_id == chat_id
                ))
                config = result.scalar_one_or_none()
                if config is None:
                    config = GroupAntiSpamConfig(user_id=owner_id, chat_id=chat_id)
                    session.add(config)
                config.max_messages = count
                config.window_seconds = window
                await session.commit()
            answer = "آستانه ضداسپم ذخیره شد."
        elif kind == "group_join_channel":
            channel = value.replace("https://t.me/", "").replace("http://t.me/", "").strip("@/")
            if not re.fullmatch(r"[A-Za-z0-9_]{5,32}", channel):
                raise ValueError("یوزرنیم کانال عمومی معتبر نیست")
            async with AsyncSessionLocal() as session:
                result = await session.execute(select(GroupSettings).where(
                    GroupSettings.user_id == owner_id, GroupSettings.chat_id == chat_id
                ))
                group = result.scalar_one_or_none()
                if group is None:
                    group = GroupSettings(user_id=owner_id, chat_id=chat_id)
                    session.add(group)
                group.force_join_channel = channel
                group.force_join = True
                await session.commit()
            answer = "کانال عضویت اجباری ثبت شد."
        elif kind == "tool_calculate":
            if not value or len(value) > 120:
                raise ValueError("عبارت محاسباتی باید بین ۱ تا ۱۲۰ نویسه باشد")
            normalized = value.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")).replace("٫", ".")
            result = _safe_calculate(normalized)
            answer = f"نتیجه محاسبه: {result}"
        elif kind == "tool_translate":
            parts = value.split(maxsplit=1)
            if len(parts) != 2 or not re.fullmatch(r"[a-z]{2,3}", parts[0].lower()):
                raise ValueError("قالب ترجمه: کد زبان و متن؛ نمونه: en سلام")
            translated = await translate_text(parts[1], parts[0].lower())
            answer = "ترجمه:\n" + translated
        elif kind == "tool_weather":
            answer = await current_weather_text(value)
        elif kind == "extension_animation":
            fixed_style = pending.get("role")
            if fixed_style in {"type", "word", "blink"}:
                body = value
                style = fixed_style
            else:
                parts = value.split(maxsplit=1)
                if len(parts) != 2 or parts[0].lower() not in {"تایپ", "کلمه", "چشمک", "type", "word", "blink"}:
                    raise ValueError("قالب: تایپ متن دلخواه یا کلمه متن دلخواه یا چشمک متن دلخواه")
                style = {"تایپ":"type", "کلمه":"word", "چشمک":"blink"}.get(parts[0].lower(), parts[0].lower())
                body = parts[1]
            if not body or len(body) > 200:
                raise ValueError("متن انیمیشن باید بین ۱ تا ۲۰۰ نویسه باشد.")
            command = f".anim {style} {body}"
            async with AsyncSessionLocal() as session:
                task = SelfbotTask(owner_id=owner_id, chat_id=owner_id, task_type="selfbot_command",
                                   payload=json.dumps({"command": command}, ensure_ascii=False), status="pending")
                session.add(task)
                await session.commit()
                await session.refresh(task)
            answer = f"انیمیشن برای اجرای حساب شخصی ثبت شد (شناسه کار: {task.id})."
        elif kind == "extension_selfdestruct":
            parts = value.split(maxsplit=1)
            if len(parts) != 2:
                raise ValueError("قالب: 30s متن پیام یا 5m متن پیام")
            seconds = parse_duration(parts[0])
            if not 5 <= seconds <= MAX_SELF_DESTRUCT_SECONDS:
                raise ValueError("مدت باید بین ۵ ثانیه تا یک ساعت باشد.")
            command = f".selfdestruct {parts[0]} {parts[1]}"
            async with AsyncSessionLocal() as session:
                task = SelfbotTask(owner_id=owner_id, chat_id=owner_id, task_type="selfbot_command",
                                   payload=json.dumps({"command": command}, ensure_ascii=False), status="pending")
                session.add(task)
                await session.commit()
                await session.refresh(task)
            answer = f"پیام زمان‌دار برای اجرای حساب شخصی ثبت شد (شناسه کار: {task.id})."
        elif kind == "text_base64_encode":
            answer = "Base64:\n" + encode_base64(value)
        elif kind == "text_base64_decode":
            answer = "متن رمزگشایی‌شده:\n" + decode_base64(value)
        elif kind == "text_hash":
            answer = "SHA-256:\n" + sha256_text(value)
        elif kind == "text_stats":
            stats = text_statistics(value)
            answer = (
                f"تعداد نویسه‌ها: {stats['characters']}\n"
                f"بدون فاصله: {stats['characters_without_spaces']}\n"
                f"کلمات: {stats['words']}\n"
                f"خطوط: {stats['lines']}"
            )
        elif kind == "text_json":
            answer = "JSON قالب‌بندی‌شده:\n" + pretty_json(value)
        elif kind in {"media_url", "media_message_link", "media_video_note_link"}:
            if len(value) > 2048 or not value.startswith(("https://", "http://")):
                raise ValueError("لینک HTTP یا HTTPS معتبر وارد کن")
            if kind != "media_url" and not re.match(r"^https?://(?:www\.)?(?:t\.me|telegram\.me)/", value, re.I):
                raise ValueError("برای این عملیات لینک پیام تلگرام لازم است")
            task_type = {"media_url": "media_url_download", "media_message_link": "media_message_link", "media_video_note_link": "media_video_note_link"}[kind]
            async with AsyncSessionLocal() as session:
                task = SelfbotTask(owner_id=owner_id, chat_id=chat_id, task_type=task_type, payload=json.dumps({"url": value}, ensure_ascii=False), status="pending")
                session.add(task)
                await session.commit()
                await session.refresh(task)
            answer = f"درخواست رسانه با شناسه {task.id} به سلف‌بات فرستاده شد."
        elif kind in {"block_user", "unblock_user"}:
            target = value.strip()
            if not re.fullmatch(r"(?:@?[A-Za-z0-9_]{5,32}|[0-9]{5,20})", target):
                raise ValueError("شناسه عددی یا نام کاربری معتبر وارد کن")
            task_type = "user_block" if kind == "block_user" else "user_unblock"
            async with AsyncSessionLocal() as session:
                task = SelfbotTask(owner_id=owner_id, chat_id=owner_id, task_type=task_type,
                                   payload=json.dumps({"target": target}, ensure_ascii=False), status="pending")
                session.add(task)
                await session.commit()
                await session.refresh(task)
            answer = f"درخواست با شناسه {task.id} برای اجرای نشست شخصی ثبت شد."
        elif kind in {"silence_add", "silence_remove"}:
            if not value.isdigit() or not 5 <= len(value) <= 20:
                raise ValueError("شناسه عددی تلگرام معتبر وارد کن")
            target_id = int(value)
            async with AsyncSessionLocal() as session:
                if kind == "silence_add":
                    existing = await session.execute(select(SilenceList).where(
                        SilenceList.user_id == owner_id, SilenceList.target_id == target_id
                    ))
                    if existing.scalar_one_or_none() is None:
                        session.add(SilenceList(user_id=owner_id, target_id=target_id))
                else:
                    await session.execute(delete(SilenceList).where(
                        SilenceList.user_id == owner_id, SilenceList.target_id == target_id
                    ))
                await session.commit()
            answer = "فهرست سکوت به‌روزرسانی شد."
        elif kind in {"ai_prompt", "ai_specialist"}:
            from services.ai import SPECIALISTS
            role = pending.get("role", "general")
            if kind == "ai_specialist" and role not in SPECIALISTS:
                raise ValueError("نقش متخصص معتبر نیست")
            await message.reply_text("در حال دریافت پاسخ از مدل متصل...")
            answer_text = await AIService().generate(
                owner_id, chat_id, value,
                system_prompt=SPECIALISTS[role] if kind == "ai_specialist" else None,
            )
            await message.reply_text(answer_text[:4000])
            return
        else:
            raise ValueError("نوع ورودی پنل ناشناخته است")
        await message.reply_text("✅ " + answer)
    except (ValueError, TypeError) as exc:
        await message.reply_text("❌ " + str(exc))
    except Exception:
        logger.exception("Panel input failed")
        await message.reply_text("❌ ثبت تنظیمات انجام نشد.")


async def profile_photo_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Receive a profile photo only after the owner explicitly opens this panel action."""
    if not update.effective_user or not _is_owner(update.effective_user.id):
        return
    if not update.effective_chat or update.effective_chat.type != "private":
        return
    pending = context.user_data.get("panel_pending") or {}
    if pending.get("kind") != "profile_photo":
        return
    photo = update.effective_message.photo[-1] if update.effective_message.photo else None
    if photo is None:
        await update.effective_message.reply_text("لطفاً عکس را به‌صورت Photo ارسال کن، نه فایل ناشناس.")
        return
    try:
        telegram_file = await context.bot.get_file(photo.file_id)
        data = bytes(await telegram_file.download_as_bytearray())
        if not data or len(data) > 4 * 1024 * 1024:
            raise ValueError("حجم عکس باید حداکثر ۴ مگابایت باشد.")
        payload = {"image_base64": __import__("base64").b64encode(data).decode("ascii")}
        task_id = await _enqueue_selfbot_task(
            update.effective_user.id, update.effective_user.id, "profile_photo", payload
        )
        context.user_data.pop("panel_pending", None)
        await update.effective_message.reply_text(
            f"✅ عکس دریافت شد و برای حساب متصل ثبت شد (شناسه کار: {task_id})."
        )
    except Exception as exc:
        logger.exception("Profile photo upload failed")
        await update.effective_message.reply_text("❌ دریافت عکس انجام نشد: " + str(exc)[:160])


async def ai_key_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle private panel inputs; never accept API credentials through Telegram."""
    pending = context.user_data.pop("panel_pending", None)
    if pending:
        if not _is_owner(update.effective_user.id) or update.effective_chat.type != "private":
            await update.effective_message.reply_text("ورودی پنل فقط در گفتگوی خصوصی مالک پذیرفته می‌شود.")
            return
        await _handle_panel_input(update, context, pending)
        return

    # Clear stale state created by older versions and discard any credential-like message.
    stale_provider = context.user_data.pop("awaiting_ai_key", None)
    if stale_provider:
        await update.effective_message.reply_text(
            "برای امنیت، کلید API از طریق تلگرام دریافت نمی‌شود. "
            "آن را فقط در متغیر محیطی خصوصی میزبان تنظیم کن."
        )
        try:
            await update.effective_message.delete()
        except Exception:
            logger.warning("Could not delete a stale AI credential message", exc_info=True)


async def friends_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_owner(update.effective_user.id): return
    await update.message.reply_text(await _contact_list_text(update.effective_user.id, "friend"))


async def enemies_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_owner(update.effective_user.id): return
    await update.message.reply_text(await _contact_list_text(update.effective_user.id, "enemy"))


async def label_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_owner(update.effective_user.id): return
    if len(context.args) < 2 or context.args[0].lower() not in {"friend", "enemy", "دوست", "دشمن"} or not context.args[1].isdigit():
        await update.message.reply_text("قالب: /label friend|enemy USER_ID [نام]")
        return
    label = "friend" if context.args[0].lower() in {"friend", "دوست"} else "enemy"
    target_id = int(context.args[1])
    if target_id <= 0 or target_id == update.effective_user.id:
        await update.message.reply_text("شناسه کاربر معتبر نیست.")
        return
    name = " ".join(context.args[2:])[:128] or str(target_id)
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(ContactLabel).where(
            ContactLabel.user_id == update.effective_user.id, ContactLabel.target_id == target_id))
        item = result.scalar_one_or_none()
        if item is None:
            item = ContactLabel(user_id=update.effective_user.id, target_id=target_id)
            session.add(item)
        item.target_name, item.label = name, label
        await session.commit()
    await update.message.reply_text("برچسب ذخیره شد؛ هیچ اقدام خودکاری روی این کاربر انجام نمی‌شود.")


async def label_remove_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_owner(update.effective_user.id): return
    if len(context.args) != 1 or not context.args[0].isdigit():
        await update.message.reply_text("قالب: /labelremove USER_ID")
        return
    async with AsyncSessionLocal() as session:
        await session.execute(delete(ContactLabel).where(
            ContactLabel.user_id == update.effective_user.id, ContactLabel.target_id == int(context.args[0])))
        await session.commit()
    await update.message.reply_text("برچسب حذف شد.")


async def login_alert_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_owner(update.effective_user.id): return
    if not context.args or context.args[0].lower() not in {"on", "off", "status", "وضعیت"}:
        await update.message.reply_text("قالب: /login_alert on|off|status")
        return
    action = context.args[0].lower()
    if action in {"status", "وضعیت"}: enabled = await _login_alert_status(update.effective_user.id)
    else:
        enabled = action == "on"
        await _set_login_alerts(update.effective_user.id, enabled)
    await update.message.reply_text("هشدار ورود جدید: " + ("روشن" if enabled else "خاموش") +
        "\nاین قابلیت فقط اعلان می‌دهد و ورود را مسدود نمی‌کند.")



async def _get_group_row(session, user_id: int, chat_id: int):
    result = await session.execute(select(GroupSettings).where(
        GroupSettings.user_id == user_id, GroupSettings.chat_id == chat_id))
    return result.scalar_one_or_none()


async def group_status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_owner(update.effective_user.id): return
    if len(context.args) != 1 or not context.args[0].lstrip("-").isdigit():
        await update.message.reply_text("قالب: /group_status CHAT_ID")
        return
    chat_id = int(context.args[0])
    async with AsyncSessionLocal() as session:
        row = await _get_group_row(session, update.effective_user.id, chat_id)
        cfg_result = await session.execute(select(GroupAntiSpamConfig).where(
            GroupAntiSpamConfig.user_id == update.effective_user.id,
            GroupAntiSpamConfig.chat_id == chat_id))
        cfg = cfg_result.scalar_one_or_none()
        words_result = await session.execute(select(FilteredWord).where(
            FilteredWord.user_id == update.effective_user.id,
            FilteredWord.chat_id == chat_id))
        words = words_result.scalars().all()
    if row is None:
        await update.message.reply_text("برای این گروه هنوز تنظیمی ذخیره نشده است.")
        return
    await update.message.reply_text(
        f"وضعیت گروه {chat_id}\nضداسپم: {'روشن' if row.anti_spam else 'خاموش'} "
        f"({cfg.max_messages if cfg else 5} پیام / {cfg.window_seconds if cfg else 6} ثانیه)\n"
        f"عضویت اجباری: {'روشن' if row.force_join else 'خاموش'} "
        f"({('@' + row.force_join_channel) if row.force_join_channel else 'بدون کانال'})\n"
        f"فیلتر واژه: {'روشن' if row.word_filter else 'خاموش'}\nواژه‌های ثبت‌شده: {len(words)}"
    )


async def antispam_panel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_owner(update.effective_user.id): return
    if len(context.args) not in {2, 4} or not context.args[0].lstrip("-").isdigit() or context.args[1].lower() not in {"on", "off"}:
        await update.message.reply_text("قالب: /antispam CHAT_ID on|off [MAX_MESSAGES WINDOW_SECONDS]")
        return
    chat_id, enabled = int(context.args[0]), context.args[1].lower() == "on"
    try:
        count, window = GroupsService.normalize_anti_spam_limits(
            context.args[2] if len(context.args) == 4 else 5,
            context.args[3] if len(context.args) == 4 else 6)
    except ValueError:
        await update.message.reply_text("محدوده باید عددی باشد.")
        return
    async with AsyncSessionLocal() as session:
        row = await _get_group_row(session, update.effective_user.id, chat_id)
        if row is None:
            row = GroupSettings(user_id=update.effective_user.id, chat_id=chat_id)
            session.add(row)
        row.anti_spam = enabled
        result = await session.execute(select(GroupAntiSpamConfig).where(
            GroupAntiSpamConfig.user_id == update.effective_user.id,
            GroupAntiSpamConfig.chat_id == chat_id))
        cfg = result.scalar_one_or_none()
        if cfg is None:
            session.add(GroupAntiSpamConfig(user_id=update.effective_user.id, chat_id=chat_id,
                                            max_messages=count, window_seconds=window))
        else:
            cfg.max_messages, cfg.window_seconds = count, window
        await session.commit()
    await update.message.reply_text("ضداسپم " + ("روشن شد" if enabled else "خاموش شد") +
        (f" — {count} پیام در {window} ثانیه" if enabled else ""))


async def wordfilter_panel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_owner(update.effective_user.id): return
    if len(context.args) != 2 or not context.args[0].lstrip("-").isdigit() or context.args[1].lower() not in {"on", "off"}:
        await update.message.reply_text("قالب: /wordfilter CHAT_ID on|off")
        return
    chat_id, enabled = int(context.args[0]), context.args[1].lower() == "on"
    async with AsyncSessionLocal() as session:
        row = await _get_group_row(session, update.effective_user.id, chat_id)
        if row is None:
            row = GroupSettings(user_id=update.effective_user.id, chat_id=chat_id)
            session.add(row)
        row.word_filter = enabled
        await session.commit()
    await update.message.reply_text("فیلتر واژه " + ("روشن شد" if enabled else "خاموش شد"))


async def forcejoin_panel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_owner(update.effective_user.id): return
    if len(context.args) not in {2, 3} or not context.args[0].lstrip("-").isdigit():
        await update.message.reply_text("قالب: /forcejoin CHAT_ID on @channel یا /forcejoin CHAT_ID off")
        return
    chat_id, mode = int(context.args[0]), context.args[1].lower()
    if mode not in {"on", "off"} or (mode == "on" and len(context.args) != 3):
        await update.message.reply_text("قالب: /forcejoin CHAT_ID on @channel یا /forcejoin CHAT_ID off")
        return
    channel = None
    if mode == "on":
        try:
            channel = GroupsService.normalize_force_join_channel(context.args[2])
        except ValueError as exc:
            await update.message.reply_text(str(exc))
            return
    async with AsyncSessionLocal() as session:
        row = await _get_group_row(session, update.effective_user.id, chat_id)
        if row is None:
            row = GroupSettings(user_id=update.effective_user.id, chat_id=chat_id)
            session.add(row)
        row.force_join = mode == "on"
        if channel is not None: row.force_join_channel = channel
        await session.commit()
    await update.message.reply_text("عضویت اجباری " + ("روشن شد" if mode == "on" else "خاموش شد"))


async def filterword_panel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_owner(update.effective_user.id): return
    if len(context.args) < 2 or not context.args[0].lstrip("-").isdigit():
        await update.message.reply_text("قالب: /filterword CHAT_ID list|add WORD|delete ID|clear")
        return
    chat_id, action = int(context.args[0]), context.args[1].lower()
    async with AsyncSessionLocal() as session:
        if action == "list" and len(context.args) == 2:
            result = await session.execute(select(FilteredWord).where(
                FilteredWord.user_id == update.effective_user.id, FilteredWord.chat_id == chat_id))
            rows = result.scalars().all()
            reply = "\n".join(f"#{row.id} {row.word}" for row in rows) or "فهرست خالی است."
        elif action == "add" and len(context.args) >= 3:
            word = " ".join(context.args[2:]).strip().casefold()
            if not word or len(word) > 100:
                await update.message.reply_text("واژه باید بین ۱ تا ۱۰۰ نویسه باشد.")
                return
            result = await session.execute(select(FilteredWord).where(
                FilteredWord.user_id == update.effective_user.id,
                FilteredWord.chat_id == chat_id, FilteredWord.word == word))
            if result.scalar_one_or_none() is None:
                session.add(FilteredWord(user_id=update.effective_user.id, chat_id=chat_id, word=word))
            row = await _get_group_row(session, update.effective_user.id, chat_id)
            if row is None:
                row = GroupSettings(user_id=update.effective_user.id, chat_id=chat_id)
                session.add(row)
            row.word_filter = True
            await session.commit()
            reply = "واژه اضافه شد و فیلتر این گروه روشن شد."
        elif action == "delete" and len(context.args) == 3 and context.args[2].isdigit():
            await session.execute(delete(FilteredWord).where(
                FilteredWord.user_id == update.effective_user.id,
                FilteredWord.chat_id == chat_id, FilteredWord.id == int(context.args[2])))
            await session.commit()
            reply = "واژه حذف شد."
        elif action == "clear" and len(context.args) == 2:
            await session.execute(delete(FilteredWord).where(
                FilteredWord.user_id == update.effective_user.id, FilteredWord.chat_id == chat_id))
            await session.commit()
            reply = "فهرست واژه‌های این گروه پاک شد."
        else:
            reply = "قالب: /filterword CHAT_ID list|add WORD|delete ID|clear"
    await update.message.reply_text(reply)



async def _ask_panel_input(query, context, kind: str, prompt: str, chat_id: int = None, role: str = None):
    context.user_data["panel_pending"] = {
        "kind": kind,
        "chat_id": int(chat_id if chat_id is not None else query.from_user.id),
        "role": role,
    }
    try:
        await context.bot.send_message(query.from_user.id, prompt)
        await query.edit_message_text("پیام راهنما به گفتگوی خصوصی هلپر ارسال شد. ورودی را همان‌جا بفرست.")
    except Exception:
        context.user_data.pop("panel_pending", None)
        await query.edit_message_text("ابتدا ربات هلپر را در گفتگوی خصوصی باز و Start کن، سپس دوباره این گزینه را بزن.")


async def _direct_panel_callback(query, context, data: str):
    owner_id = query.from_user.id
    def button(label, value):
        return InlineKeyboardButton(label, callback_data="direct:" + value)

    if data == "direct:back:main":
        await query.edit_message_text("🎛 پنل اصلی", reply_markup=main_menu())
        return
    if data == "direct:back:messaging":
        await query.edit_message_text("💬 پیام‌رسانی", reply_markup=messaging_menu())
        return
    if data == "direct:back:security":
        await query.edit_message_text("🛡 امنیت", reply_markup=security_menu())
        return

    if data == "direct:menu:login_alert":
        enabled = await _login_alert_status(owner_id)
        rows = [
            [button("روشن", "login_alert:on"), button("خاموش", "login_alert:off")],
            [button("بازگشت", "back:security")],
        ]
        await query.edit_message_text(
            "هشدار ورود جدید: " + ("روشن" if enabled else "خاموش") +
            "\nاین گزینه فقط اعلان ورود جدید می‌دهد و ورود را مسدود نمی‌کند.",
            reply_markup=_inline(rows),
        )
        return

    if data == "direct:menu:contacts":
        rows = [
            [button("فهرست دوستان", "contacts:friends"), button("فهرست دشمنان", "contacts:enemies")],
            [button("راهنمای ثبت برچسب", "contacts:help")],
            [button("بازگشت", "back:security")],
        ]
        await query.edit_message_text(
            "دوست و دشمن فقط برچسب شخصی هستند و هیچ اقدام خودکاری روی افراد انجام نمی‌دهند.",
            reply_markup=_inline(rows),
        )
        return

    if data == "direct:contacts:help":
        await query.edit_message_text(
            "ثبت برچسب از طریق دستورهای هلپر:\\n"
            "/label friend USER_ID [نام]\\n"
            "/label enemy USER_ID [نام]\\n"
            "/labelremove USER_ID",
            reply_markup=_inline([[button("بازگشت", "menu:contacts")]]),
        )
        return

    if data.startswith("direct:contacts:"):
        label = data.rsplit(":", 1)[1]
        if label not in {"friends", "enemies"}:
            await query.edit_message_text("گزینه نامعتبر است.")
            return
        text = await _contact_list_text(owner_id, "friend" if label == "friends" else "enemy")
        await query.edit_message_text(
            text,
            reply_markup=_inline([[button("بازگشت", "menu:contacts")]]),
        )
        return

    if data.startswith("direct:login_alert:"):
        value = data.rsplit(":", 1)[1]
        if value not in {"on", "off"}:
            await query.edit_message_text("گزینه نامعتبر است.")
            return
        await _set_login_alerts(owner_id, value == "on")
        await _direct_panel_callback(query, context, "direct:menu:login_alert")
        return

    if data == "direct:menu:online":
        s = await _user_settings(owner_id)
        enabled = bool(s and s.always_online)
        rows = [[button("روشن", "set:online:on"), button("خاموش", "set:online:off")],
                [button("بازگشت", "back:messaging")]]
        await query.edit_message_text("وضعیت همیشه آنلاین: " + ("روشن" if enabled else "خاموش"), reply_markup=_inline(rows))
        return

    if data == "direct:menu:secretary":
        s = await _user_settings(owner_id)
        enabled = bool(s and s.secretary_enabled)
        text = (s.secretary_text if s else None) or "سلام، فعلاً آنلاین نیستم."
        delay = s.secretary_delay if s else 10
        rows = [
            [button("روشن", "set:secretary:on"), button("خاموش", "set:secretary:off")],
            [button("تغییر متن", "input:secretary_text"), button("تغییر تأخیر", "input:secretary_delay")],
            [button("بازگشت", "back:messaging")],
        ]
        await query.edit_message_text(
            "منشی: " + ("روشن" if enabled else "خاموش") + f"\nتأخیر: {delay} ثانیه\nمتن: {text[:300]}",
            reply_markup=_inline(rows),
        )
        return

    if data == "direct:menu:autoreply":
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(AutomationSettings).where(AutomationSettings.user_id == owner_id))
            cfg = result.scalar_one_or_none()
            items = await session.execute(select(AutoReply).where(AutoReply.user_id == owner_id).order_by(AutoReply.id.desc()).limit(8))
            replies = list(items.scalars().all())
        enabled = bool(cfg.auto_reply_enabled) if cfg else True
        rows = [[button("روشن", "set:autoreply:on"), button("خاموش", "set:autoreply:off")],
                [button("افزودن پاسخ", "input:auto_reply"), button("پاک‌کردن همه", "autoreply:clear")],
                [button("تطبیق شامل", "autoreply:match:contains"),
                 button("تطبیق دقیق", "autoreply:match:exact"),
                 button("شروع متن", "autoreply:match:startswith")]]
        match_mode = next((item.match_type for item in replies if item.match_type), "contains")
        for item in replies:
            rows.append([button("حذف: " + item.keyword[:24], "autoreply:delete:" + str(item.id))])
        rows.append([button("بازگشت", "back:messaging")])
        summary = "\n".join(f"• {x.keyword} → {x.reply_text[:45]}" for x in replies) or "هنوز پاسخی ثبت نشده است."
        await query.edit_message_text(
            "پاسخ خودکار: " + ("روشن" if enabled else "خاموش") +
            f"\nحالت تطبیق: {match_mode}\n" + summary,
            reply_markup=_inline(rows),
        )
        return

    if data == "direct:menu:seen":
        s = await _user_settings(owner_id)
        enabled = bool(s and s.auto_seen_enabled)
        rows = [[button("روشن", "set:seen:on"), button("خاموش", "set:seen:off")],
                [button("بازگشت", "back:messaging")]]
        await query.edit_message_text("سین خودکار: " + ("روشن" if enabled else "خاموش"), reply_markup=_inline(rows))
        return

    if data == "direct:menu:react":
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(AutomationSettings).where(AutomationSettings.user_id == owner_id))
            cfg = result.scalar_one_or_none()
            items_result = await session.execute(select(AutoReact).where(AutoReact.user_id == owner_id).limit(10))
            items = list(items_result.scalars().all())
        enabled = bool(cfg.auto_react_enabled) if cfg else True
        rows = [[button("روشن", "set:react:on"), button("خاموش", "set:react:off")],
                [button("افزودن ایموجی", "input:react_emoji"), button("پاک‌کردن همه", "react:clear")]]
        rows += [[button("حذف " + item.emoji, "react:delete:" + str(item.id))] for item in items]
        rows.append([button("بازگشت", "back:messaging")])
        emoji_text = "، ".join(item.emoji for item in items) or "ایموجی ثبت نشده است."
        await query.edit_message_text(
            "واکنش خودکار: " + ("روشن" if enabled else "خاموش") + "\nایموجی‌ها: " + emoji_text,
            reply_markup=_inline(rows),
        )
        return

    if data == "direct:menu:action":
        actions = [("⌨️ تایپ", "typing"), ("🎙 ضبط ویس", "record_voice"), ("🎥 ویدیو گرد", "record_round"),
                   ("🖼 ارسال عکس", "upload_photo"), ("🎞 ارسال ویدیو", "upload_video"),
                   ("📄 ارسال سند", "upload_document"), ("🎭 انتخاب استیکر", "choose_sticker"),
                   ("⏹ لغو اکشن", "none")]
        rows = [[button(label, "action:" + value)] for label, value in actions]
        rows.append([button("بازگشت", "back:messaging")])
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(ActionStatus).where(ActionStatus.user_id == owner_id))
            current = result.scalar_one_or_none()
        current_name = current.action_type if current and current.enabled else "خاموش"
        await query.edit_message_text(
            "اکشن انتخابی فعلی: " + current_name +
            "\nبا انتخاب یک گزینه، وضعیت ذخیره می‌شود و روی رویدادهای ورودی واجد شرایط اعمال خواهد شد.",
            reply_markup=_inline(rows),
        )
        return

    if data == "direct:menu:format":
        rows = [[button("بولد", "format:bold"), button("ایتالیک", "format:italic")],
                [button("زیرخط", "format:underline"), button("خط‌خورده", "format:strike")],
                [button("مونو", "format:code"), button("اسپویلر", "format:spoiler")],
                [button("خاموش", "format:normal"), button("بازگشت", "back:messaging")]]
        s = await _user_settings(owner_id)
        fmt = s.text_format if s else "normal"
        await query.edit_message_text("قالب فعلی پیام‌های متنی خروجی: " + fmt, reply_markup=_inline(rows))
        return

    if data == "direct:menu:block":
        rows = [[button("بلاک کاربر", "input:block_user"), button("رفع بلاک", "input:unblock_user")],
                [button("بازگشت", "back:security")]]
        await query.edit_message_text(
            "برای بلاک یا رفع بلاک، نام کاربری یا شناسه عددی را وارد کن. درخواست با نشست حساب شخصی اجرا می‌شود.",
            reply_markup=_inline(rows),
        )
        return

    if data == "direct:menu:silence":
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(SilenceList).where(
                SilenceList.user_id == owner_id
            ).order_by(SilenceList.id.desc()).limit(12))
            items = list(result.scalars().all())
        rows = [[button("حذف سکوت " + str(item.target_id), "silence:remove:" + str(item.target_id))] for item in items]
        rows.extend([
            [button("افزودن شناسه", "input:silence_add"), button("حذف با شناسه", "input:silence_remove")],
            [button("پاک‌کردن همه", "silence:clear"), button("بازگشت", "back:security")],
        ])
        await query.edit_message_text(
            "فهرست سکوت:\n" + ("\n".join("• " + str(item.target_id) for item in items) if items else "خالی است."),
            reply_markup=_inline(rows),
        )
        return

    if data.startswith("direct:silence:remove:"):
        target_id = int(data.rsplit(":", 1)[1])
        async with AsyncSessionLocal() as session:
            await session.execute(delete(SilenceList).where(
                SilenceList.user_id == owner_id, SilenceList.target_id == target_id
            ))
            await session.commit()
        await _direct_panel_callback(query, context, "direct:menu:silence")
        return

    if data == "direct:silence:clear":
        async with AsyncSessionLocal() as session:
            await session.execute(delete(SilenceList).where(SilenceList.user_id == owner_id))
            await session.commit()
        await _direct_panel_callback(query, context, "direct:menu:silence")
        return

    if data == "direct:menu:guard":
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(ChatGuard).where(ChatGuard.user_id == owner_id))
            guard = result.scalar_one_or_none()
        enabled = bool(guard and guard.enabled)
        rows = [[button("روشن", "set:guard:on"), button("خاموش", "set:guard:off")],
                [button("بازگشت", "back:security")]]
        await query.edit_message_text(
            "نگهبان چت: " + ("روشن" if enabled else "خاموش") +
            "\nنسخه فعلی متن پیام‌های حذف/ویرایش‌شده را در حافظه محدود نگه می‌دارد؛ رسانه‌ها بازیابی نمی‌شوند.",
            reply_markup=_inline(rows),
        )
        return

    if data == "direct:menu:groups":
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(GroupSettings).where(GroupSettings.user_id == owner_id).order_by(GroupSettings.chat_id.desc()).limit(20))
            groups = list(result.scalars().all())
        rows = [[button(str(item.chat_id), "group:open:" + str(item.chat_id))] for item in groups]
        rows.append([button("➕ ثبت شناسه گروه", "input:group_add")])
        rows.append([button("بازگشت", "back:main")])
        await query.edit_message_text("گروه‌های شناسایی‌شده (شناسه گروه را انتخاب کن):" if groups else "هنوز گروهی ثبت نشده؛ سلف‌بات را در یک گروه فعال کن و دوباره بیا.", reply_markup=_inline(rows))
        return

    if data.startswith("direct:group:open:"):
        chat_id = int(data.rsplit(":", 1)[1])
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(GroupSettings).where(GroupSettings.user_id == owner_id, GroupSettings.chat_id == chat_id))
            group = result.scalar_one_or_none()
            spam_result = await session.execute(select(GroupAntiSpamConfig).where(GroupAntiSpamConfig.user_id == owner_id, GroupAntiSpamConfig.chat_id == chat_id))
            spam = spam_result.scalar_one_or_none()
            words_result = await session.execute(select(FilteredWord).where(
                FilteredWord.user_id == owner_id, FilteredWord.chat_id == chat_id
            ).order_by(FilteredWord.id.desc()).limit(8))
            words = list(words_result.scalars().all())
        if group is None:
            await query.edit_message_text("گروه پیدا نشد.")
            return
        rows = [
            [button("ضداسپم: " + ("روشن" if group.anti_spam else "خاموش"), f"group:toggle:{chat_id}:anti_spam:{'off' if group.anti_spam else 'on'}")],
            [button("فیلتر واژه: " + ("روشن" if group.word_filter else "خاموش"), f"group:toggle:{chat_id}:word_filter:{'off' if group.word_filter else 'on'}")],
            [button("عضویت اجباری: " + ("روشن" if group.force_join else "خاموش"), f"group:toggle:{chat_id}:force_join:{'off' if group.force_join else 'on'}")],
            [button("افزودن واژه", f"group:word:{chat_id}"), button("ثبت کانال", f"group:channel:{chat_id}")],
            [button("آستانه ضداسپم", f"group:limits:{chat_id}"), button("پاک‌کردن واژه‌ها", f"group:wordclear:{chat_id}")],
            [button("تگ ادمین‌ها", f"group:admins:{chat_id}"), button("قفل‌های همین گروه", f"locks:open:{chat_id}")],
        ]
        limits = f"\nآستانه: {spam.max_messages} پیام / {spam.window_seconds} ثانیه" if spam else ""
        if words:
            rows.extend([[button("حذف واژه: " + item.word[:18], f"group:worddel:{chat_id}:{item.id}")] for item in words])
        channel = group.force_join_channel or "ثبت نشده"
        await query.edit_message_text(f"مدیریت گروه {chat_id}\nکانال عضویت اجباری: {channel}{limits}", reply_markup=_inline(rows))
        return

    if data.startswith("direct:group:toggle:"):
        _, _, _, chat_text, field, enabled_text = data.split(":")
        chat_id = int(chat_text)
        enabled = enabled_text == "on"
        if field == "force_join" and enabled:
            async with AsyncSessionLocal() as session:
                result = await session.execute(select(GroupSettings).where(
                    GroupSettings.user_id == owner_id, GroupSettings.chat_id == chat_id
                ))
                group = result.scalar_one_or_none()
            if not group or not group.force_join_channel:
                await _ask_panel_input(
                    query, context, "group_join_channel",
                    "برای فعال‌کردن عضویت اجباری، ابتدا یوزرنیم عمومی کانال را بفرست؛ نمونه: @my_channel",
                    chat_id=chat_id,
                )
                return
        await _set_group_flag(owner_id, chat_id, field, enabled)
        await _direct_panel_callback(query, context, "direct:group:open:" + str(chat_id))
        return

    if data.startswith("direct:group:limits:"):
        chat_id = int(data.rsplit(":", 1)[1])
        await _ask_panel_input(query, context, "group_spam_limits",
                               "دو عدد را با فاصله بفرست: حداکثر پیام و بازه ثانیه؛ نمونه ۵ ۶.",
                               chat_id=chat_id)
        return

    if data.startswith("direct:group:wordclear:"):
        chat_id = int(data.rsplit(":", 1)[1])
        async with AsyncSessionLocal() as session:
            await session.execute(delete(FilteredWord).where(
                FilteredWord.user_id == owner_id, FilteredWord.chat_id == chat_id
            ))
            await session.commit()
        await _direct_panel_callback(query, context, "direct:group:open:" + str(chat_id))
        return

    if data.startswith("direct:group:worddel:"):
        parts = data.split(":")
        chat_id, word_id = int(parts[3]), int(parts[4])
        async with AsyncSessionLocal() as session:
            await session.execute(delete(FilteredWord).where(
                FilteredWord.user_id == owner_id,
                FilteredWord.chat_id == chat_id,
                FilteredWord.id == word_id,
            ))
            await session.commit()
        await _direct_panel_callback(query, context, "direct:group:open:" + str(chat_id))
        return

    if data.startswith("direct:group:word:") or data.startswith("direct:group:channel:"):
        parts = data.split(":")
        kind = "group_filter_word" if parts[2] == "word" else "group_join_channel"
        chat_id = int(parts[3])
        prompt = "واژه موردنظر را بفرست." if kind == "group_filter_word" else "یوزرنیم عمومی کانال را با @ یا بدون آن بفرست."
        await _ask_panel_input(query, context, kind, prompt, chat_id=chat_id)
        return

    if data.startswith("direct:group:admins:"):
        chat_id = int(data.rsplit(":", 1)[1])
        try:
            task_id = await _enqueue_selfbot_task(
                owner_id, chat_id, "selfbot_command", {"command": ".تگ ادمین"}
            )
            await query.edit_message_text(
                f"درخواست فهرست/تگ مدیران با نشست شخصی در گروه ثبت شد (شناسه کار: {task_id}). "
                "فقط مدیران غیرربات در خروجی ذکر می‌شوند."
            )
        except Exception as exc:
            await query.edit_message_text("ثبت درخواست مدیران ناموفق بود: " + str(exc)[:140])
        return

    if data == "direct:menu:locks":
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(GroupSettings).where(GroupSettings.user_id == owner_id).order_by(GroupSettings.chat_id.desc()).limit(20))
            groups = list(result.scalars().all())
        rows = [[button(str(item.chat_id), "locks:open:" + str(item.chat_id))] for item in groups]
        rows.append([button("بازگشت", "back:security")])
        await query.edit_message_text("گروه موردنظر برای مدیریت قفل‌ها را انتخاب کن:" if groups else "گروهی برای تنظیم قفل ثبت نشده است.", reply_markup=_inline(rows))
        return

    if data.startswith("direct:locks:open:"):
        chat_id = int(data.rsplit(":", 1)[1])
        lock_names = {"link":"لینک","username":"یوزرنیم","photo":"عکس","reply":"ریپلای","sticker":"استیکر","gif":"گیف","forward":"فوروارد","pv":"پیام خصوصی"}
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(LockSettings).where(LockSettings.user_id == owner_id, LockSettings.chat_id == chat_id))
            lock = result.scalar_one_or_none()
        rows = []
        for key, label in lock_names.items():
            state = bool(getattr(lock, "lock_" + key, False)) if lock else False
            rows.append([button(label + (": روشن" if state else ": خاموش"), f"lock:{chat_id}:{key}:{'off' if state else 'on'}")])
        rows.append([button("بازگشت", "menu:locks")])
        await query.edit_message_text(f"قفل‌های گروه {chat_id}", reply_markup=_inline(rows))
        return

    if data.startswith("direct:lock:"):
        _, _, chat_text, lock_type, value = data.split(":")
        await _set_lock(owner_id, int(chat_text), lock_type, value == "on")
        await _direct_panel_callback(query, context, "direct:locks:open:" + chat_text)
        return

    if data == "direct:menu:tools":
        rows = [
            [button("اطلاعات حساب", "tool:info"), button("پینگ هلپر", "tool:ping")],
            [button("پینگ حساب سلف", "tool:selfping")],
            [button("ماشین‌حساب", "input:tool_calculate"), button("ترجمه", "input:tool_translate")],
            [button("بازی‌های تلگرام", "tool:cheat"), button("آب‌وهوا", "input:tool_weather")],
            [button("ارز و طلا", "tool:currency")],
            [button("انیمیشن متن", "input:extension_animation"), button("پیام خودحذف‌شونده", "input:extension_selfdestruct")],
            [button("ابزارهای متنی", "menu:texttools")],
            [button("بازگشت", "back:main")],
        ]
        await query.edit_message_text(
            "جعبه ابزار\n"
            "اطلاعات از حساب تلگرامی شما در همین گفتگو خوانده می‌شود؛ پینگ، زمان پاسخ درخواست واقعی Bot API را می‌سنجد.\n"
            "ماشین‌حساب و ابزارهای متن محلی‌اند؛ ترجمه و آب‌وهوا به اینترنت نیاز دارند.",
            reply_markup=_inline(rows),
        )
        return

    if data == "direct:menu:extensions":
        rows = [
            [button("⌨️ انیمیشن تایپ", "extension:anim:type")],
            [button("🧩 انیمیشن کلمه‌ای", "extension:anim:word")],
            [button("✨ انیمیشن چشمک", "extension:anim:blink")],
            [button("⏳ پیام با حذف خودکار", "input:extension_selfdestruct")],
            [button("💵 نرخ زنده ارز و طلا", "tool:currency")],
            [button("🔙 بازگشت", "menu:tools")],
        ]
        await query.edit_message_text(
            "🧩 افزونه‌های SELFIX\n"
            "انیمیشن و پیام زمان‌دار از طریق نشست حساب شخصی اجرا می‌شوند.\n"
            "مدت خودحذف: ۵ ثانیه تا یک ساعت.",
            reply_markup=_inline(rows),
        )
        return

    if data == "direct:menu:texttools":
        rows = [
            [button("Base64 رمزگذاری", "input:text_base64_encode"), button("Base64 رمزگشایی", "input:text_base64_decode")],
            [button("SHA-256", "input:text_hash"), button("آمار متن", "input:text_stats")],
            [button("قالب‌بندی JSON", "input:text_json")],
            [button("بازگشت", "menu:tools")],
        ]
        await query.edit_message_text(
            "ابزارهای متنی محلی\nمتن فقط برای انجام همان عملیات پردازش می‌شود و در دیتابیس ذخیره نمی‌شود.",
            reply_markup=_inline(rows),
        )
        return

    if data == "direct:tool:cheat":
        rows = [
            [button("⚽ فوتبال", "cheat_football"), button("🏀 بسکتبال", "cheat_basket")],
            [button("🎳 بولینگ", "cheat_bowling"), button("🎲 تاس", "cheat_dice")],
            [button("🎯 دارت", "cheat_dart")],
            [button("بازگشت", "menu:tools")],
        ]
        await query.edit_message_text(
            "بازی‌ها از حساب شخصی اجرا می‌شوند. نتیجه را تلگرام به‌صورت تصادفی تعیین می‌کند و قابل تضمین یا دست‌کاری نیست.",
            reply_markup=_inline(rows),
        )
        return

    if data.startswith("direct:cheat_"):
        game_commands = {
            "direct:cheat_football": ".فوتبال",
            "direct:cheat_basket": ".بسکتبال",
            "direct:cheat_bowling": ".بولینگ",
            "direct:cheat_dice": ".تاس",
            "direct:cheat_dart": ".دارت",
        }
        command = game_commands.get(data)
        if not command:
            await query.edit_message_text("بازی ناشناخته است.", reply_markup=_inline([[button("بازگشت", "menu:tools")]]))
            return
        task_id = await _enqueue_selfbot_task(
            owner_id, owner_id, "selfbot_command", {"command": command}
        )
        await query.edit_message_text(
            f"درخواست اجرای بازی در حساب شخصی ثبت شد (شناسه کار: {task_id}). نتیجه تصادفی است.",
            reply_markup=_inline([[button("بازگشت", "tool:cheat")]]),
        )
        return

    if data == "direct:tool:info":
        rows = [
            [button("اطلاعات حساب متصل", "tool:selfinfo")],
            [button("راهنمای اطلاعات فرد با ریپلای", "tool:replyinfo")],
            [button("بازگشت", "menu:tools")],
        ]
        await query.edit_message_text(
            "اطلاعات از حساب شخصی متصل خوانده می‌شود. برای شناسایی فرد دیگر، "
            "در همان گفتگوی تلگرام روی پیام او ریپلای کن و فرمان .آیدی را اجرا کن.",
            reply_markup=_inline(rows),
        )
        return

    if data == "direct:tool:selfinfo":
        task_id = await _enqueue_selfbot_task(
            owner_id, owner_id, "selfbot_command", {"command": ".آیدی"}
        )
        await query.edit_message_text(
            f"درخواست اطلاعات حساب شخصی ثبت شد (شناسه کار: {task_id})؛ خروجی در Saved Messages حساب متصل قرار می‌گیرد.",
            reply_markup=_inline([[button("بازگشت", "tool:info")]]),
        )
        return

    if data == "direct:tool:replyinfo":
        await query.edit_message_text(
            "برای دیدن اطلاعات یک شخص: در گفتگوی او روی پیامش ریپلای کن و «.آیدی» را بفرست. "
            "تلگرام فقط اطلاعاتی را برمی‌گرداند که نشست شخصی به آن دسترسی دارد.",
            reply_markup=_inline([[button("بازگشت", "tool:info")]]),
        )
        return

    if data == "direct:tool:selfping":
        task_id = await _enqueue_selfbot_task(
            owner_id, owner_id, "selfbot_command", {"command": ".پینگ"}
        )
        await query.edit_message_text(
            f"درخواست پینگ حساب شخصی ثبت شد (شناسه کار: {task_id})؛ نتیجه در Saved Messages ظاهر می‌شود.",
            reply_markup=_inline([[button("بازگشت", "menu:tools")]]),
        )
        return

    if data == "direct:tool:ping":
        started = asyncio.get_running_loop().time()
        await context.bot.send_chat_action(chat_id=owner_id, action="typing")
        elapsed_ms = (asyncio.get_running_loop().time() - started) * 1000
        await query.edit_message_text(
            f"پینگ واقعی Bot API: {elapsed_ms:.0f} ms",
            reply_markup=_inline([[button("اندازه‌گیری دوباره", "tool:ping")], [button("بازگشت", "menu:tools")]]),
        )
        return

    if data == "direct:tool:currency":
        try:
            config = RatesConfig.from_env()
            snapshot = await get_rates(config, force=True)
            text = format_snapshot(snapshot, config)
        except Exception:
            logger.exception("Panel rates lookup failed")
            text = "❌ دریافت نرخ‌ها ناموفق بود؛ کمی بعد دوباره تلاش کن."
        await query.edit_message_text(
            text,
            reply_markup=_inline([[button("🔄 به‌روزرسانی نرخ‌ها", "tool:currency")], [button("بازگشت", "menu:tools")]]),
        )
        return

    if data == "direct:menu:media":
        target = int(context.user_data.get("media_target_chat") or owner_id)
        rows = [[button("دانلود از لینک (اینستاگرام/تیک‌تاک و ...)", "media:input:media_url")],
                [button("دانلود از لینک پیام تلگرام", "media:input:media_message_link")],
                [button("راهنمای دانلود با ریپلای", "media:reply-guide")],
                [button("تبدیل لینک ویدیو به ویدیوگرد", "media:input:media_video_note_link")],
                [button("راهنمای تبدیل با ریپلای", "media:round-reply-guide")],
                [button("انتخاب مقصد خروجی", "media:targets")],
                [button("بازگشت", "back:main")]]
        await query.edit_message_text(f"رسانه؛ مقصد فعلی: {target}\nبرای لینک پیام خصوصی، حساب سلف‌بات باید به آن گفتگو دسترسی داشته باشد.", reply_markup=_inline(rows))
        return

    if data == "direct:media:reply-guide":
        await query.edit_message_text(
            "برای دانلود رسانه‌ای که در همان گفتگو دریافت کرده‌ای: در حساب شخصی روی پیام رسانه ریپلای کن و «.دانلود» را بفرست. "
            "این حالت به ریپلای واقعی در همان گفتگو نیاز دارد و از دکمه پنل نمی‌تواند پیام مرجع را حدس بزند.",
            reply_markup=_inline([[button("بازگشت", "menu:media")]]),
        )
        return

    if data == "direct:media:round-reply-guide":
        await query.edit_message_text(
            "برای تبدیل ویدیو به ویدیوگرد: در حساب شخصی روی پیام ویدیویی ریپلای کن و «.ویدیو گرد» را بفرست. "
            "ویدیو باید شرایط و محدودیت‌های تلگرام را داشته باشد.",
            reply_markup=_inline([[button("بازگشت", "menu:media")]]),
        )
        return

    if data == "direct:media:targets":
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(GroupSettings).where(GroupSettings.user_id == owner_id).order_by(GroupSettings.chat_id.desc()).limit(20))
            groups = list(result.scalars().all())
        rows = [[button("گروه " + str(item.chat_id), "media:target:" + str(item.chat_id))] for item in groups]
        rows.append([button("Saved Messages", "media:target:" + str(owner_id))])
        rows.append([button("بازگشت", "menu:media")])
        await query.edit_message_text("مقصد ارسال رسانه را انتخاب کن:", reply_markup=_inline(rows))
        return

    if data.startswith("direct:media:target:"):
        context.user_data["media_target_chat"] = int(data.rsplit(":", 1)[1])
        await _direct_panel_callback(query, context, "direct:menu:media")
        return

    if data.startswith("direct:media:input:"):
        kind = data.rsplit(":", 1)[1]
        target = int(context.user_data.get("media_target_chat") or owner_id)
        prompts = {
            "media_url": "لینک رسانه را بفرست.",
            "media_message_link": "لینک پیام تلگرام دارای رسانه را بفرست.",
            "media_video_note_link": "لینک پیام تلگرام دارای ویدیو را بفرست؛ ویدیو باید حداکثر ۶۰ ثانیه باشد.",
        }
        await _ask_panel_input(query, context, kind, prompts[kind], chat_id=target)
        return

    if data == "direct:menu:ai":
        rows = [
            [InlineKeyboardButton("اتصال Gemini", callback_data="ai_provider_gemini"),
             InlineKeyboardButton("اتصال ChatGPT", callback_data="ai_provider_chatgpt")],
            [InlineKeyboardButton("اتصال DeepSeek", callback_data="ai_provider_deepseek"),
             InlineKeyboardButton("اتصال Grok", callback_data="ai_provider_grok")],
            [button("پرسش از مدل فعال", "ai:prompt")],
            [button("متخصص‌ها", "menu:specialists")],
            [button("وضعیت اتصال", "ai:status"), button("خاموش‌کردن", "ai:disable")],
            [button("بازگشت", "back:main")],
        ]
        await query.edit_message_text(
            "هوش مصنوعی اختیاری است. کلید هر مدل را فقط در متغیر محیطی خصوصی میزبان تنظیم کن (GEMINI_API_KEY / OPENAI_API_KEY / DEEPSEEK_API_KEY / XAI_API_KEY) و سپس سرویس را راه‌اندازی مجدد کن. کلید را در تلگرام نفرست. درخواست‌ها به سرویس‌دهنده انتخاب‌شده ارسال می‌شوند و ممکن است هزینه داشته باشند.",
            reply_markup=_inline(rows),
        )
        return

    if data.startswith("direct:ai:prompt"):
        await _ask_panel_input(query, context, "ai_prompt", "درخواستت را بفرست؛ متن به سرویس‌دهندهٔ انتخابی ارسال می‌شود.", chat_id=owner_id)
        return

    if data.startswith("direct:ai:specialist:"):
        role = data.rsplit(":", 1)[1]
        await _ask_panel_input(query, context, "ai_specialist", "درخواستت را برای این متخصص بفرست.", chat_id=owner_id, role=role)
        return

    if data.startswith("direct:extension:anim:"):
        style = data.rsplit(":", 1)[1]
        prompts = {"type":"متن را برای انیمیشن تایپ بفرست (حداکثر ۲۰۰ نویسه).",
                   "word":"متن را برای نمایش کلمه‌به‌کلمه بفرست (حداکثر ۲۰۰ نویسه).",
                   "blink":"متن را برای افکت چشمک بفرست (حداکثر ۲۰۰ نویسه)."}
        if style not in prompts:
            await query.edit_message_text("سبک انیمیشن ناشناخته است.", reply_markup=_inline([[button("بازگشت","menu:extensions")]]))
            return
        await _ask_panel_input(query, context, "extension_animation", prompts[style], chat_id=owner_id, role=style)
        return

    if data.startswith("direct:input:"):
        kind = data.rsplit(":", 1)[1]
        prompts = {
            "profile_name": "نام جدید پروفایل را بفرست (حداکثر ۶۴ نویسه).",
            "profile_bio": "بیوی جدید پروفایل را بفرست (حداکثر ۷۰ نویسه).",
            "profile_copy": "یوزرنیم یا شناسه عددی فرد را برای کپی اطلاعات عمومی پروفایل بفرست.",
            "profile_timezone": "منطقه زمانی IANA را بفرست؛ نمونه Europe/Paris.",
            "group_add": "شناسه عددی گروه را بفرست؛ نمونه: -1001234567890",
            "secretary_text": "متن جدید منشی را بفرست.",
            "secretary_delay": "تأخیر منشی را به ثانیه (۰ تا ۳۰۰) بفرست.",
            "auto_reply": "پاسخ را به شکل «کلمه = متن پاسخ» بفرست.",
            "react_emoji": "ایموجی واکنش را بفرست.",
            "block_user": "نام کاربری یا شناسه عددی کاربر را برای بلاک بفرست.",
            "unblock_user": "نام کاربری یا شناسه عددی کاربر را برای رفع بلاک بفرست.",
            "silence_add": "شناسه عددی کاربر را برای افزودن به فهرست سکوت بفرست.",
            "silence_remove": "شناسه عددی کاربر را برای حذف از فهرست سکوت بفرست.",
            "tool_calculate": "عبارت ریاضی را بفرست؛ نمونه: (12 + 8) * 3",
            "tool_translate": "کد زبان مقصد و متن را بفرست؛ نمونه: en سلام",
            "tool_weather": "نام شهر را بفرست؛ نمونه: Paris یا Tehran",
            "extension_animation": "سبک و متن را بفرست؛ نمونه: تایپ سلام دنیا یا word hello world یا چشمک متن",
            "extension_selfdestruct": "مدت و متن پیام را بفرست؛ نمونه: 30s این پیام پس از ۳۰ ثانیه حذف می‌شود (حداکثر یک ساعت).",
            "text_base64_encode": "متن را برای تبدیل به Base64 بفرست.",
            "text_base64_decode": "رشته Base64 را برای رمزگشایی بفرست.",
            "text_hash": "متن را برای محاسبه SHA-256 بفرست.",
            "text_stats": "متن را برای شمارش نویسه، کلمه و خط بفرست.",
            "text_json": "رشته JSON را برای اعتبارسنجی و قالب‌بندی بفرست.",
        }
        await _ask_panel_input(query, context, kind, prompts[kind], chat_id=owner_id)
        return

    if data.startswith("direct:set:"):
        _, _, name, value = data.split(":")
        enabled = value == "on"
        if name in {"secretary", "seen", "online"}:
            await _set_user_flag(owner_id, {"secretary":"secretary_enabled","seen":"auto_seen_enabled","online":"always_online"}[name], enabled)
        elif name in {"autoreply", "react"}:
            await _set_automation_flag(owner_id, {"autoreply":"auto_reply_enabled","react":"auto_react_enabled"}[name], enabled)
        elif name == "guard":
            await _set_guard(owner_id, enabled)
        if name == "autoreply": target = "direct:menu:autoreply"
        elif name == "react": target = "direct:menu:react"
        elif name == "secretary": target = "direct:menu:secretary"
        elif name == "seen": target = "direct:menu:seen"
        elif name == "online": target = "direct:menu:online"
        else: target = "direct:menu:guard"
        await _direct_panel_callback(query, context, target)
        return

    if data.startswith("direct:action:"):
        action = data.rsplit(":", 1)[1]
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(ActionStatus).where(ActionStatus.user_id == owner_id))
            status = result.scalar_one_or_none()
            if status is None:
                status = ActionStatus(user_id=owner_id)
                session.add(status)
            status.action_type = action
            status.enabled = action != "none"
            await session.commit()
        await query.edit_message_text("اکشن ذخیره شد: " + action + ("؛ روی پیام ورودی بعدی اجرا می‌شود." if action != "none" else "؛ خاموش شد."))
        return

    if data.startswith("direct:format:"):
        fmt = data.rsplit(":", 1)[1]
        if fmt not in {"bold","italic","underline","strike","code","spoiler","normal"}:
            await query.edit_message_text("قالب نامعتبر است.")
            return
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(UserSettings).where(UserSettings.user_id == owner_id))
            setting = result.scalar_one_or_none()
            if setting is None:
                setting = UserSettings(user_id=owner_id)
                session.add(setting)
            setting.text_format = fmt
            await session.commit()
        await query.edit_message_text("قالب پیام‌های متنی خروجی ذخیره شد: " + fmt)
        return

    if data.startswith("direct:autoreply:delete:"):
        item_id = int(data.rsplit(":", 1)[1])
        async with AsyncSessionLocal() as session:
            await session.execute(delete(AutoReply).where(AutoReply.id == item_id, AutoReply.user_id == owner_id))
            await session.commit()
        await _direct_panel_callback(query, context, "direct:menu:autoreply")
        return

    if data == "direct:autoreply:clear":
        async with AsyncSessionLocal() as session:
            await session.execute(delete(AutoReply).where(AutoReply.user_id == owner_id))
            await session.commit()
        await _direct_panel_callback(query, context, "direct:menu:autoreply")
        return

    if data.startswith("direct:autoreply:match:"):
        mode = data.rsplit(":", 1)[1]
        if mode not in {"contains", "exact", "startswith"}:
            await query.edit_message_text("حالت تطبیق نامعتبر است.")
            return
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(AutoReply).where(AutoReply.user_id == owner_id))
            for item in result.scalars().all():
                item.match_type = mode
            await session.commit()
        await _direct_panel_callback(query, context, "direct:menu:autoreply")
        return

    if data.startswith("direct:react:delete:"):
        item_id = int(data.rsplit(":", 1)[1])
        async with AsyncSessionLocal() as session:
            await session.execute(delete(AutoReact).where(AutoReact.id == item_id, AutoReact.user_id == owner_id))
            await session.commit()
        await _direct_panel_callback(query, context, "direct:menu:react")
        return

    if data == "direct:react:clear":
        async with AsyncSessionLocal() as session:
            await session.execute(delete(AutoReact).where(AutoReact.user_id == owner_id))
            await session.commit()
        await _direct_panel_callback(query, context, "direct:menu:react")
        return

    if data.startswith("direct:ai:status"):
        status = await AIService().status(owner_id)
        await query.edit_message_text(
            f"وضعیت: {'روشن' if status['enabled'] else 'خاموش'}\nمدل فعال: {status['active_provider'] or 'تنظیم نشده'}\nمدل‌های متصل: {', '.join(status['configured']) or 'هیچ‌کدام'}",
            reply_markup=_inline([[button("پرسش", "ai:prompt"), button("بازگشت", "menu:ai")]]),
        )
        return

    if data == "direct:ai:disable":
        await AIService().set_enabled(owner_id, False)
        await query.edit_message_text("هوش مصنوعی خاموش شد.")
        return

    if data == "direct:menu:specialists":
        rows = [[button("برنامه‌نویسی", "ai:specialist:programming")],
                [button("نویسندگی", "ai:specialist:writing")],
                [button("ترجمه", "ai:specialist:translation")],
                [button("آموزشی", "ai:specialist:study")],
                [button("عمومی", "ai:specialist:general")],
                [button("بازگشت", "menu:ai")]]
        await query.edit_message_text("نقش متخصص را انتخاب کن:", reply_markup=_inline(rows))
        return


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    if data.startswith("admin:revoke:"):
        if not _is_admin(query.from_user.id):
            await query.edit_message_text("⛔ فقط مدیر اصلی مجاز است.")
            return
        try:
            target_id = int(data.rsplit(":", 1)[1])
        except ValueError:
            await query.edit_message_text("شناسه نامعتبر است.")
            return
        async with AsyncSessionLocal() as db:
            await db.execute(delete(AuthorizedSelfbotUser).where(AuthorizedSelfbotUser.user_id == target_id))
            await db.execute(delete(SessionData).where(SessionData.user_id == target_id))
            await db.commit()
        await login_manager.cancel_login(target_id)
        await _refresh_authorized_users()
        await query.edit_message_text("کاربر از دسترسی SELFIX حذف شد.")
        return
    if not _is_owner(query.from_user.id):
        await query.edit_message_text("⛔️ دسترسی ندارید.")
        return
    if data == "system_status":
        await query.edit_message_text(
            await _system_status_text(query.from_user.id),
            reply_markup=back_main(),
        )
        return
    if data == "cloudflare_status":
        if not cloudflare_sync.enabled:
            await query.edit_message_text(
                "☁️ اتصال Cloudflare تنظیم نشده است.\n"
                "CLOUDFLARE_API_URL و CLOUDFLARE_API_TOKEN را فقط در محیط امن میزبان تنظیم کن.",
                reply_markup=back_main(),
            )
            return
        try:
            status = await cloudflare_sync.get_status()
            state = "🟢 آنلاین" if status["connected"] else "⚪ آفلاین / heartbeat قدیمی"
            details = (
                f"نسخه: {status['version']}\n"
                f"وضعیت: {status['state']}\n"
                f"آخرین heartbeat: {status['last_seen'] or 'ثبت نشده'}"
            )
            await query.edit_message_text(
                "☁️ وضعیت Cloudflare\n" + state + "\n" + details,
                reply_markup=back_main(),
            )
        except Exception:
            logger.warning("Could not read Cloudflare status", exc_info=True)
            await query.edit_message_text(
                "⚠️ وضعیت Cloudflare دریافت نشد. آدرس Worker، دسترسی D1 و Secret را بررسی کن؛\n"
                "سلف محلی مستقل از این اتصال باقی می‌ماند.",
                reply_markup=back_main(),
            )
        return
    if data.startswith("direct:"):
        await _direct_panel_callback(query, context, data)
        return
    direct_routes = {
        "profile_name": "direct:input:profile_name",
        "profile_bio": "direct:input:profile_bio",
        "profile_copy": "direct:input:profile_copy",
        "msg_secretary": "direct:menu:secretary",
        "msg_autoreply": "direct:menu:autoreply",
        "msg_autoseen": "direct:menu:seen",
        "msg_autoreact": "direct:menu:react",
        "msg_action": "direct:menu:action",
        "msg_textformat": "direct:menu:format",
        "msg_anim": "direct:menu:extensions",
        "msg_online": "direct:menu:online",
        "sec_guard": "direct:menu:guard",
        "sec_block": "direct:menu:block",
        "sec_silence": "direct:menu:silence",
        "sec_locks": "direct:menu:locks",
        "sec_antilogin": "direct:menu:login_alert",
        "sec_friend": "direct:menu:contacts",
        "panel_friends": "direct:contacts:friends",
        "panel_enemies": "direct:contacts:enemies",
        "media_dl_url": "direct:menu:media",
        "media_videonote": "direct:menu:media",
        "tool_translate": "direct:input:tool_translate",
        "tool_calc": "direct:input:tool_calculate",
        "tool_weather": "direct:input:tool_weather",
        "tool_ping": "direct:tool:ping",
        "tool_info": "direct:tool:info",
        "tool_cheat": "direct:tool:cheat",
        "tool_currency": "direct:tool:currency",
        "tool_extensions": "direct:menu:extensions",
        "menu_group": "direct:menu:groups",
        "menu_media": "direct:menu:media",
        "menu_tools": "direct:menu:tools",
        "menu_ai": "direct:menu:ai",
        "menu_specialist": "direct:menu:specialists",
        # Legacy group shortcuts now open the real group selector and its
        # persisted controls instead of returning command-only instructions.
        "grp_spam": "direct:menu:groups",
        "grp_forcejoin": "direct:menu:groups",
        "grp_filter": "direct:menu:groups",
        "grp_tagadmins": "direct:menu:groups",
        "grp_status": "direct:menu:groups",
        # Legacy lock shortcuts must open the real per-group lock controls.
        "lock_link": "direct:menu:locks",
        "lock_username": "direct:menu:locks",
        "lock_photo": "direct:menu:locks",
        "lock_reply": "direct:menu:locks",
        "lock_sticker": "direct:menu:locks",
        "lock_gif": "direct:menu:locks",
        "lock_forward": "direct:menu:locks",
        "lock_pv": "direct:menu:locks",
        "act_none": "direct:action:none",
    }
    if data in direct_routes:
        await _direct_panel_callback(query, context, direct_routes[data])
        return
    aliases = {
        "menu:ai": "direct:menu:ai",
        "menu:groups": "direct:menu:groups",
        "menu:media": "direct:menu:media",
        "menu:locks": "direct:menu:locks",
        "menu:contacts": "direct:menu:contacts",
        "login_alert:on": "direct:login_alert:on",
        "login_alert:off": "direct:login_alert:off",
        "contacts:friends": "direct:contacts:friends",
        "contacts:enemies": "direct:contacts:enemies",
        "contacts:help": "direct:contacts:help",
        "back:messaging": "menu_messaging",
        "back:security": "menu_security",
        "back:main": "back_main",
        "ai:prompt": "direct:ai:prompt",
        "ai:status": "direct:ai:status",
        "ai:disable": "direct:ai:disable",
        "media:targets": "direct:media:targets",
    }
    if data in aliases:
        target = aliases[data]
        if target.startswith("direct:"):
            await _direct_panel_callback(query, context, target)
        else:
            await query.edit_message_text("از منوی اصلی یک بخش را انتخاب کن.", reply_markup=main_menu())
        return
    if data == "self_devices":
        task_id = await _enqueue_selfbot_task(
            query.from_user.id, query.from_user.id, "selfbot_command", {"command": ".devices"}
        )
        await query.edit_message_text(
            f"درخواست فهرست نشست‌ها و دستگاه‌های حساب ثبت شد (شناسه کار: {task_id}).\n"
            "گزارش در Saved Messages حساب متصل قرار می‌گیرد.",
            reply_markup=back_main(),
        )
        return
    if data == "self_connect_qr":
        ok, message, qr_image = await login_manager.start_qr_login(query.from_user.id)
        if not ok or qr_image is None:
            await query.edit_message_text("❌ " + message, reply_markup=back_main())
            return
        await query.edit_message_text(
            "🔗 QR ورود آماده شد. تصویر را در همین گفتگوی خصوصی دریافت می‌کنی.",
            reply_markup=back_main(),
        )
        await context.bot.send_photo(
            chat_id=query.from_user.id,
            photo=qr_image,
            caption=message,
        )
        asyncio.create_task(_complete_qr_login(query.from_user.id, context.bot))
        return
    if data.startswith("ai:specialist:"):
        await _direct_panel_callback(query, context, "direct:ai:specialist:" + data.rsplit(":", 1)[1])
        return
    if data.startswith("media:input:"):
        await _direct_panel_callback(query, context, "direct:media:input:" + data.rsplit(":", 1)[1])
        return
    if data.startswith("media:target:"):
        await _direct_panel_callback(query, context, "direct:media:target:" + data.rsplit(":", 1)[1])
        return
    if data == "menu:texttools":
        await _direct_panel_callback(query, context, "direct:menu:texttools")
        return
    if data.startswith("tool:"):
        await _direct_panel_callback(query, context, "direct:tool:" + data.split(":", 1)[1])
        return
    if data.startswith("group:") or data.startswith("locks:open:"):
        if data.startswith("group:open:"):
            await _direct_panel_callback(query, context, "direct:group:open:" + data.rsplit(":", 1)[1])
            return
        if data.startswith("group:toggle:"):
            parts = data.split(":")
            await _direct_panel_callback(query, context, f"direct:group:toggle:{parts[2]}:{parts[3]}:{parts[4]}")
            return
        if data.startswith("group:word:"):
            await _direct_panel_callback(query, context, "direct:group:word:" + data.rsplit(":", 1)[1])
            return
        if data.startswith("group:channel:"):
            await _direct_panel_callback(query, context, "direct:group:channel:" + data.rsplit(":", 1)[1])
            return
        if data.startswith("group:admins:"):
            await _direct_panel_callback(query, context, "direct:group:admins:" + data.rsplit(":", 1)[1])
            return
        if data.startswith("group:limits:"):
            await _direct_panel_callback(query, context, "direct:group:limits:" + data.rsplit(":", 1)[1])
            return
        if data.startswith("group:wordclear:"):
            await _direct_panel_callback(query, context, "direct:group:wordclear:" + data.rsplit(":", 1)[1])
            return
        if data.startswith("group:worddel:"):
            parts = data.split(":")
            if len(parts) == 4:
                await _direct_panel_callback(
                    query, context,
                    f"direct:group:worddel:{parts[2]}:{parts[3]}",
                )
            else:
                await query.edit_message_text("شناسه واژه نامعتبر است.")
            return
        if data.startswith("locks:open:"):
            await _direct_panel_callback(query, context, "direct:locks:open:" + data.rsplit(":", 1)[1])
            return
    if data.startswith("lock:"):
        parts = data.split(":")
        await _direct_panel_callback(query, context, f"direct:lock:{parts[1]}:{parts[2]}:{parts[3]}")
        return
    if data.startswith("action:"):
        await _direct_panel_callback(query, context, "direct:action:" + data.rsplit(":", 1)[1])
        return
    if data.startswith("format:"):
        await _direct_panel_callback(query, context, "direct:format:" + data.rsplit(":", 1)[1])
        return
    if data.startswith("input:"):
        await _direct_panel_callback(query, context, "direct:input:" + data.rsplit(":", 1)[1])
        return
    if data.startswith("set:"):
        await _direct_panel_callback(query, context, "direct:" + data)
        return
    if data.startswith("autoreply:"):
        await _direct_panel_callback(query, context, "direct:" + data)
        return
    if data.startswith("react:"):
        await _direct_panel_callback(query, context, "direct:" + data)
        return

    if data == "back_main":
        await query.edit_message_text("🎛 **پنل اصلی**", reply_markup=main_menu(), parse_mode="Markdown")
    elif data == "menu_ai":
        context.user_data.pop("awaiting_ai_key", None)
        await query.edit_message_text(
            "🤖 **هوش مصنوعی (اختیاری)**\nیکی از سرویس‌ها را انتخاب کن. برای هر سرویس باید کلید API اختصاصی خودت را وارد کنی. "
            "کلید فقط در همین گفتگوی خصوصی دریافت، رمزنگاری و سپس پیام ورودی حذف می‌شود.",
            reply_markup=ai_menu(),
            parse_mode="Markdown",
        )
    elif data.startswith("ai_provider_"):
        provider = data.removeprefix("ai_provider_")
        if provider not in PROVIDERS:
            await query.edit_message_text("مدل ناشناخته است.", reply_markup=ai_menu())
        else:
            try:
                await AIService().set_active_provider(query.from_user.id, provider)
                await query.edit_message_text(
                    f"✅ {PROVIDERS[provider]['label']} انتخاب شد. اکنون از بخش AI درخواستت را اجرا کن.",
                    reply_markup=ai_menu(),
                )
            except Exception:
                env_names = {
                    "gemini": "GEMINI_API_KEY",
                    "chatgpt": "OPENAI_API_KEY",
                    "deepseek": "DEEPSEEK_API_KEY",
                    "grok": "XAI_API_KEY",
                }
                await query.edit_message_text(
                    f"برای فعال‌کردن {PROVIDERS[provider]['label']}، مقدار {env_names[provider]} را "
                    "در فایل .env خصوصی میزبان یا Secret Store قرار بده و سرویس را راه‌اندازی مجدد کن.\n"
                    "کلید API را داخل تلگرام یا این گفتگو نفرست.",
                    reply_markup=ai_menu(),
                )
    elif data == "ai_status":
        status = await AIService().status(query.from_user.id)
        configured = "، ".join(status["configured"]) or "هیچ‌کدام"
        active = status["active_provider"] or "تنظیم نشده"
        await query.edit_message_text(
            f"وضعیت: {'روشن' if status['enabled'] else 'خاموش'}\nمدل فعال: {active}\nمدل‌های متصل: {configured}",
            reply_markup=ai_menu(),
        )
    elif data == "ai_disable":
        await AIService().set_enabled(query.from_user.id, False)
        await query.edit_message_text("هوش مصنوعی خاموش شد. کلیدهای ذخیره‌شده حذف نشدند.", reply_markup=ai_menu())
    elif data == "menu_specialist":
        await query.edit_message_text(
            "🧠 **متخصص**\nیکی از نقش‌ها را انتخاب کن؛ سپس دستور نمایش‌داده‌شده را در گفتگوی سلف‌بات همراه درخواستت بفرست.",
            reply_markup=specialist_menu(),
            parse_mode="Markdown",
        )
    elif data.startswith("specialist_"):
        role = data.removeprefix("specialist_")
        examples = {
            "programming": ".متخصص برنامه‌نویسی درخواستت",
            "writing": ".متخصص نویسندگی موضوعت",
            "translation": ".متخصص ترجمه متن و زبان مقصد",
            "study": ".متخصص آموزشی سوالت",
            "general": ".متخصص عمومی درخواستت",
        }
        command = examples.get(role)
        if command:
            await query.edit_message_text(
                "این فرمان را در گفتگوی سلف‌بات ارسال کن:\n" + command +
                "\nبرای اجرا باید ابتدا حداقل یک مدل در بخش AI متصل شده باشد.",
                reply_markup=specialist_menu(),
            )
        else:
            await query.edit_message_text("نقش ناشناخته است.", reply_markup=specialist_menu())

    elif data == "menu_profile":
        await query.edit_message_text("👤 **پروفایل**", reply_markup=profile_menu(), parse_mode="Markdown")
    elif data == "profile_clock":
        s = await _user_settings(query.from_user.id)
        timezone_name = getattr(s, "timezone", None) if s else None
        timezone_name = timezone_name or settings.TIMEZONE
        await query.edit_message_text(
            "⏰ **ساعت زنده**\nمنطقه زمانی فعلی: " + timezone_name +
            "\nتلگرام منطقه زمانی دستگاه را در اختیار ربات نمی‌گذارد؛ آن را از گزینه زیر انتخاب کن.",
            reply_markup=clock_menu(), parse_mode="Markdown"
        )
    elif data.startswith("clock_format_"):
        fmt = data.removeprefix("clock_format_")
        if fmt not in {"time", "seconds", "date", "jalali", "jalali_seconds"}:
            await query.edit_message_text("فرمت ساعت نامعتبر است.", reply_markup=clock_menu())
            return
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(UserSettings).where(UserSettings.user_id == query.from_user.id))
            setting = result.scalar_one_or_none()
            if setting is None:
                setting = UserSettings(user_id=query.from_user.id)
                session.add(setting)
            setting.clock_format = fmt
            await session.commit()
        await query.edit_message_text("فرمت ساعت ذخیره شد: " + fmt, reply_markup=clock_menu())
    elif data == "clock_timezone":
        await _ask_panel_input(
            query, context, "profile_timezone",
            "منطقه زمانی خودت را با نام IANA بفرست؛ نمونه: Europe/Paris یا Asia/Tehran. تلگرام منطقه زمانی دستگاه را به ربات نمی‌دهد.",
            chat_id=query.from_user.id,
        )
    elif data.startswith("clock_"):
        commands = {
            "on_name": ".ساعت روشن اسم",
            "on_bio": ".ساعت روشن بیو",
            "on_both": ".ساعت روشن هر دو",
            "off": ".ساعت خاموش",
        }
        command = commands.get(data.removeprefix("clock_"))
        if not command:
            await query.edit_message_text("گزینه ساعت ناشناخته است.", reply_markup=clock_menu())
            return
        try:
            task_id = await _enqueue_selfbot_task(
                query.from_user.id, query.from_user.id, "selfbot_command",
                {"command": command},
            )
            await query.edit_message_text(
                f"⏰ درخواست ثبت شد (شناسه کار: {task_id}).\n"
                "سلف‌بات پس از دریافت فرمان، ساعت را در نام یا بیو تنظیم می‌کند.",
                reply_markup=clock_menu(),
            )
        except Exception as exc:
            await query.edit_message_text(
                "❌ ثبت درخواست انجام نشد: " + str(exc)[:160],
                reply_markup=clock_menu(),
            )
    elif data == "profile_name":
        await query.edit_message_text("✏️ دستور را در سلف‌بات بفرست:\n.اسم نام جدید", reply_markup=back_to("menu_profile"))
    elif data == "profile_bio":
        await query.edit_message_text("📝 دستور را در سلف‌بات بفرست:\n.بیو متن جدید", reply_markup=back_to("menu_profile"))
    elif data == "profile_photo":
        context.user_data["panel_pending"] = {"kind": "profile_photo", "chat_id": query.from_user.id}
        try:
            await context.bot.send_message(
                query.from_user.id,
                "🎨 عکس جدید پروفایل را همین‌جا به‌صورت عکس ارسال کن (حداکثر ۴ مگابایت). "
                "فقط عکس ارسالی برای تغییر عکس پروفایل حساب متصل استفاده می‌شود."
            )
            await query.edit_message_text(
                "منتظر دریافت عکس در گفتگوی خصوصی هلپر هستم.",
                reply_markup=back_to("menu_profile"),
            )
        except Exception:
            context.user_data.pop("panel_pending", None)
            await query.edit_message_text(
                "ابتدا گفتگوی خصوصی هلپر را باز کن و Start بزن.",
                reply_markup=back_to("menu_profile"),
            )
    elif data == "profile_copy":
        await query.edit_message_text("برای کپی اطلاعات عمومی: .کپی پروفایل @username یا ریپلای به پیام کاربر", reply_markup=back_to("menu_profile"))

    elif data == "menu_messaging":
        await query.edit_message_text("💬 **پیام‌رسانی**", reply_markup=messaging_menu(), parse_mode="Markdown")
    elif data == "msg_secretary":
        await query.edit_message_text(
            "🧾 **منشی خودکار**\n"
            "روشن/خاموش: .منشی روشن یا .منشی خاموش\n"
            "تغییر متن: .متن منشی متن دلخواه\n"
            "تأخیر: .تایم منشی 10",
            reply_markup=back_to("menu_messaging"),
        )
    elif data == "msg_autoreply":
        await query.edit_message_text(
            "💬 **پاسخ خودکار**\n"
            "افزودن: .پاسخ سلام = علیک\n"
            "فهرست: .لیست پاسخ\n"
            "حذف: .حذف پاسخ ID یا کلمه\n"
            "حالت تطبیق: .نوع پاسخ شامل/دقیق/ابتدا\n"
            "روشن/خاموش: .پاسخ روشن یا .پاسخ خاموش\n"
            "پاکسازی: .پاکسازی پاسخ",
            reply_markup=back_to("menu_messaging"),
        )
    elif data == "msg_autoseen":
        await query.edit_message_text("👁 سین خودکار: .سین روشن یا .سین خاموش", reply_markup=back_to("menu_messaging"))
    elif data == "msg_autoreact":
        await query.edit_message_text(
            "😍 **واکنش خودکار**\n"
            "روشن/خاموش: .ریکشن روشن یا .ریکشن خاموش\n"
            "انتخاب ایموجی: .ریکشن ایموجی 🔥\n"
            "فهرست: .ریکشن لیست\n"
            "حذف: .ریکشن حذف ID | پاکسازی: .ریکشن پاکسازی",
            reply_markup=back_to("menu_messaging"),
        )
    elif data == "msg_online":
        await query.edit_message_text("🟢 همیشه آنلاین: .آنلاین روشن یا .آنلاین خاموش", reply_markup=back_to("menu_messaging"))
    elif data == "msg_action":
        await query.edit_message_text(
            "⚡ **مدیریت اکشن‌ها**\nیکی از گزینه‌ها را انتخاب کن؛ دستور مربوطه در سلف‌بات نمایش داده می‌شود.",
            reply_markup=action_menu(),
            parse_mode="Markdown",
        )
    elif data.startswith("act_"):
        # Legacy action buttons must change the persisted setting directly;
        # showing a command without applying it made these controls appear broken.
        action_names = {
            "act_typing": "typing",
            "act_voice": "record_voice",
            "act_round": "record_round",
            "act_photo": "upload_photo",
            "act_video": "upload_video",
            "act_doc": "upload_document",
            "act_sticker": "choose_sticker",
            "act_game": "game",
        }
        if data == "act_online":
            await _direct_panel_callback(query, context, "direct:menu:online")
            return
        action = action_names.get(data)
        if action is None:
            await query.edit_message_text("اکشن ناشناخته است.", reply_markup=action_menu())
            return
        await _direct_panel_callback(query, context, "direct:action:" + action)
    elif data == "msg_textformat":
        await query.edit_message_text(
            "✍️ قالب‌بندی پیام‌های خروجی:\n"
            ".فرمت بولد | ایتالیک | زیرخط | خطخورده | مونو | اسپویلر | عادی\n"
            "نمونه: .فرمت بولد\nبرای بازگشت: .فرمت عادی",
            reply_markup=back_to("menu_messaging"),
        )
    elif data == "menu_security":
        await query.edit_message_text("🛡 **امنیت**", reply_markup=security_menu(), parse_mode="Markdown")
    elif data == "sec_guard":
        await query.edit_message_text("🛡 نگهبان: .نگهبان روشن یا .نگهبان خاموش", reply_markup=back_to("menu_security"))
    elif data == "sec_locks":
        await query.edit_message_text("🔒 **قفل‌ها**", reply_markup=locks_menu(), parse_mode="Markdown")
    elif data.startswith("lock_"):
        lock_names = {
            "link": "لینک", "username": "یوزرنیم", "photo": "عکس",
            "reply": "ریپلای", "sticker": "استیکر", "gif": "گیف",
            "forward": "فوروارد", "pv": "پیوی",
        }
        key = data.removeprefix("lock_")
        name = lock_names.get(key, key)
        await query.edit_message_text(
            f"برای فعال‌سازی: .قفل {name}\nبرای غیرفعال‌سازی: .باز {name}",
            reply_markup=locks_menu(),
        )
    elif data == "sec_block":
        await query.edit_message_text("⛔ روی پیام کاربر ریپلای کن و .بلاک یا .آنبلاک را بفرست.", reply_markup=back_to("menu_security"))
    elif data == "sec_silence":
        await query.edit_message_text(
            "🔇 روی پیام کاربر ریپلای کن و .سکوت را بفرست.\n"
            "فهرست: .لیست سکوت | پاکسازی: .پاکسازی سکوت\n"
            "لغو سکوت با ریپلای: .حذف سکوت",
            reply_markup=back_to("menu_security"),
        )
    elif data == "sec_spy":
        await query.edit_message_text(
            "این گزینه در نسخه فعلی فقط جایگاه نمایشی دارد و قابلیت نظارت واقعی ندارد. "
            "برای حفظ حریم خصوصی، پایش مخفیانه افراد پیاده‌سازی نمی‌شود.",
            reply_markup=back_to("menu_security"),
        )
    elif data == "sec_friend":
        await query.edit_message_text(
            "🤝 مدیریت مستقیم دوست و دشمن\n/friends و /enemies برای مشاهده\n"
            "/label friend USER_ID [نام] یا /label enemy USER_ID [نام] برای ثبت\n"
            "/labelremove USER_ID برای حذف. برچسب‌ها اقدامی خودکار ندارند.",
            reply_markup=back_to("menu_security"),
        )
    elif data == "panel_friends":
        await query.edit_message_text(await _contact_list_text(query.from_user.id, "friend"), reply_markup=back_to("menu_security"))
    elif data == "panel_enemies":
        await query.edit_message_text(await _contact_list_text(query.from_user.id, "enemy"), reply_markup=back_to("menu_security"))
    elif data == "login_alert_on":
        await _set_login_alerts(query.from_user.id, True)
        await query.edit_message_text("🔐 هشدار ورود جدید روشن شد؛ این قابلیت فقط اعلان می‌دهد.", reply_markup=back_to("menu_security"))
    elif data == "login_alert_off":
        await _set_login_alerts(query.from_user.id, False)
        await query.edit_message_text("🔐 هشدار ورود جدید خاموش شد.", reply_markup=back_to("menu_security"))
    elif data == "sec_antilogin":
        enabled = await _login_alert_status(query.from_user.id)
        await query.edit_message_text(
            "🔐 وضعیت هشدار ورود: " + ("روشن" if enabled else "خاموش") +
            "\nبرای تغییر از /login_alert on یا /login_alert off استفاده کن. ورود مسدود نمی‌شود.",
            reply_markup=back_to("menu_security"),
        )
    elif data == "menu_group":
        await query.edit_message_text("👥 **گروه**", reply_markup=group_menu(), parse_mode="Markdown")
    elif data == "grp_status":
        await query.edit_message_text("📊 برای مشاهده وضعیت ذخیره‌شده گروه، شناسه عددی گروه را به /group_status CHAT_ID بده.", reply_markup=back_to("menu_group"))
    elif data == "grp_tagadmins":
        await query.edit_message_text("🏷 دستور در سلف‌بات: .تگ ادمین", reply_markup=back_to("menu_group"))
    elif data == "grp_spam":
        await query.edit_message_text(
            "📢 تنظیم مستقیم از هلپر با شناسه گروه:\n"
            "/antispam CHAT_ID on 5 6 یا /antispam CHAT_ID off\n"
            "مشاهده تنظیمات: /group_status CHAT_ID",
            reply_markup=back_to("menu_group"),
        )
    elif data == "grp_filter":
        await query.edit_message_text(
            "🚫 تنظیم مستقیم از هلپر:\n"
            "/wordfilter CHAT_ID on|off\n"
            "/filterword CHAT_ID add WORD\n"
            "/filterword CHAT_ID list|delete ID|clear\n"
            "مشاهده تنظیمات: /group_status CHAT_ID",
            reply_markup=back_to("menu_group"),
        )
    elif data == "grp_forcejoin":
        await query.edit_message_text(
            "📌 تنظیم مستقیم از هلپر:\n"
            "/forcejoin CHAT_ID on @channel\n/forcejoin CHAT_ID off\n"
            "سلف برای بررسی عضویت باید به کانال دسترسی داشته باشد و برای حذف پیام‌ها مجوز لازم گروه را داشته باشد.",
            reply_markup=back_to("menu_group"),
        )
    elif data in {"grp_tabchi", "grp_del", "grp_firstcomment"}:
        await query.edit_message_text(
            "🚧 این گزینه هنوز backend اجرایی ندارد؛ هیچ ارسال انبوه، حذف زمان‌بندی‌شده یا کامنت خودکاری اجرا نمی‌شود.",
            reply_markup=back_to("menu_group"),
        )

    elif data == "menu_media":
        await query.edit_message_text("📥 **رسانه**", reply_markup=media_menu(), parse_mode="Markdown")
    elif data == "media_dl_url":
        await query.edit_message_text("⬇️ لینک‌دار: .دانلود https://...\nاز روی ریپلای: روی رسانه ریپلای کن و .دانلود را بفرست.", reply_markup=back_to("menu_media"))
    elif data == "media_videonote":
        await query.edit_message_text("🎥 روی ویدیو ریپلای کن و دستور .ویدیو گرد را بفرست.", reply_markup=back_to("menu_media"))
    elif data == "media_voice":
        await query.edit_message_text("برای نمایش مشخصات ویس/صوت، روی رسانه ریپلای کن و .مشخصات رسانه را بفرست. دانلود: ریپلای + .دانلود", reply_markup=back_to("menu_media"))
    elif data == "media_screen":
        await query.edit_message_text("اسکرین‌شات از صفحه دستگاه از داخل سلف‌بات قابل دسترسی نیست؛ برای رسانه‌های تلگرام از .مشخصات رسانه استفاده کن.", reply_markup=back_to("menu_media"))
    elif data == "media_content":
        await query.edit_message_text("تولید محتوا به سرویس تولیدی جداگانه نیاز دارد و در این نسخه فعال نیست.", reply_markup=back_to("menu_media"))
    elif data == "menu_tools":
        await query.edit_message_text("🧰 **جعبه ابزار**", reply_markup=tools_menu(), parse_mode="Markdown")
    elif data == "tool_info":
        await query.edit_message_text("🆔 دستور در سلف‌بات: .آیدی (برای اطلاعات پیام، روی پیام ریپلای کن)", reply_markup=back_to("menu_tools"))
    elif data == "tool_ping":
        await query.edit_message_text("📶 دستور در سلف‌بات: .پینگ", reply_markup=back_to("menu_tools"))
    elif data == "tool_calc":
        await query.edit_message_text("🧮 دستور در سلف‌بات: .حساب 2+2", reply_markup=back_to("menu_tools"))
    elif data == "tool_translate":
        await query.edit_message_text("🌐 نمونه: .ترجمه en سلام", reply_markup=back_to("menu_tools"))
    elif data == "tool_currency":
        await query.edit_message_text("💵 دستور: .ارز — منبع معتبر و زنده قیمت بازار ایران هنوز متصل نیست؛ بنابراین فعلاً قیمت ساختگی نمایش داده نمی‌شود.", reply_markup=back_to("menu_tools"))
    elif data == "tool_weather":
        await query.edit_message_text(
            "🌦 وضعیت هوای زنده شهرها\n"
            "در سلف‌بات دستور زیر را بفرست: .هوا Tehran\n"
            "یا از نام انگلیسی شهر استفاده کن: .weather Paris",
            reply_markup=back_to("menu_tools"),
        )
    elif data == "tool_search":
        await query.edit_message_text("🔍 جستجو در همین گفتگو: .جستجو عبارت\nگزارش فهرست‌های شخصی: .گزارش", reply_markup=back_to("menu_tools"))
    elif data == "tool_cheat":
        await query.edit_message_text(
            "🎮 **بازی‌های تلگرام**\n"
            "یکی از بازی‌ها را انتخاب کن. دستور فقط یک بار ارسال می‌شود و نتیجه را تلگرام به‌صورت تصادفی تعیین می‌کند.",
            reply_markup=cheat_menu(),
            parse_mode="Markdown",
        )
    elif data.startswith("cheat_"):
        await _direct_panel_callback(query, context, "direct:" + data)

    elif data == "menu_vtr":
        await query.edit_message_text(
            "💎 **بخش اختصاصی**\n"
            "این قسمت در حال حاضر منوی نمایشی است و قابلیت اجرایی مستقلی ندارد. "
            "تا زمان تکمیل backend، هیچ عملکردی به این گزینه نسبت داده نمی‌شود.",
            reply_markup=back_main(),
        )
    elif data == "panel_help":
        await query.edit_message_text(
            "📚 راهنمای پنل SELFIX\n\n"
            "تمام تنظیمات مدیریتی از دکمه‌های همین پنل انجام می‌شود.\n"
            "• پروفایل: نام، بیو، ساعت زنده، لوگو و کپی پروفایل\n"
            "• پیام‌رسانی: منشی، پاسخ خودکار، سین، ریکشن، اکشن و قالب متن\n"
            "• امنیت: نگهبان، قفل‌ها، بلاک، سکوت و هشدار ورود\n"
            "• گروه‌ها: ضداسپم، فیلتر واژه، عضویت اجباری و فهرست مدیران\n"
            "• رسانه: دانلود لینک، دانلود پیام تلگرام و تبدیل ویدیوگرد\n"
            "• ابزارها: ترجمه، محاسبه، پینگ، ارز/طلا، بازی و ابزار متن\n\n"
            "هرجا محدودیت مجوز، نیاز به نشست شخصی یا قابلیت درحال‌توسعه وجود داشته باشد، "
            "پنل همان‌جا اعلام می‌کند. نتیجه بازی‌های تلگرام تصادفی است.",
            reply_markup=main_menu(),
        )
    elif data == "self_status":
        session = await login_manager.get_session(query.from_user.id)
        status = "🟢 نشست ذخیره‌شده موجود است" if session else "🔴 نشست ذخیره‌شده‌ای وجود ندارد"
        api_status = "آماده" if settings.API_ID and settings.API_HASH else "تنظیم نشده"
        rows = [
            [InlineKeyboardButton("🔗 اتصال با QR", callback_data="self_connect_qr")],
            [InlineKeyboardButton("📱 دستگاه‌ها و نشست‌ها", callback_data="self_devices")],
            [InlineKeyboardButton("🩺 گزارش زنده از سلف", callback_data="self_status_live")],
            [InlineKeyboardButton("🔙 منوی اصلی", callback_data="back_main")],
        ]
        await query.edit_message_text(
            f"🔌 **وضعیت نشست:** {status}\n"
            f"⚙️ **تنظیمات برنامه تلگرام روی میزبان:** {api_status}\n\n"
            "برای اتصال، QR را با برنامه رسمی تلگرام اسکن کن. کد ورود و رمز دومرحله‌ای را به هلپر نفرست. "
            "API_ID و API_HASH همچنان لازم‌اند، اما فقط در Secretهای خصوصی میزبان قرار می‌گیرند.",
            reply_markup=_inline(rows), parse_mode="Markdown"
        )
    elif data == "self_status_live":
        session = await login_manager.get_session(query.from_user.id)
        if not session:
            await query.edit_message_text("نشست حساب ثبت نشده است؛ ابتدا با QR متصل شو.", reply_markup=back_main())
            return
        if not await is_runtime_enabled(query.from_user.id):
            await query.edit_message_text("اجرای سلف این حساب خاموش است؛ ابتدا /start را در گفتگوی خصوصی هلپر بفرست.", reply_markup=back_main())
            return
        task_id = await _enqueue_selfbot_task(
            query.from_user.id, query.from_user.id, "selfbot_command",
            {"command": ".وضعیت سلف"},
        )
        await query.edit_message_text(
            f"درخواست گزارش زنده ثبت شد (شناسه کار: {task_id}). نتیجه در Saved Messages حساب شخصی نمایش داده می‌شود.",
            reply_markup=back_main(),
        )
    else:
        await query.edit_message_text("🚧 این گزینه هنوز handler اجرایی ندارد.", reply_markup=back_main())


async def _complete_qr_login(user_id: int, bot):
    success, message = await login_manager.finish_qr_login(user_id)
    try:
        await bot.send_message(
            chat_id=user_id,
            text=("✅ " if success else "⚠️ ") + message,
            reply_markup=main_menu() if success else back_main(),
        )
    except Exception:
        logger.exception("Could not notify owner about QR login result")


async def login_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_owner(update.effective_user.id):
        await update.effective_message.reply_text("⛔️ دسترسی ندارید.")
        return
    if not update.effective_chat or update.effective_chat.type != "private":
        await update.effective_message.reply_text("برای امنیت حساب، اتصال QR فقط در گفتگوی خصوصی هلپر انجام می‌شود.")
        return
    ok, message, qr_image = await login_manager.start_qr_login(update.effective_user.id)
    if not ok or qr_image is None:
        await update.effective_message.reply_text("❌ " + message)
        return
    await update.effective_message.reply_photo(photo=qr_image, caption=message)
    asyncio.create_task(_complete_qr_login(update.effective_user.id, context.bot))

async def login_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await login_manager.cancel_login(update.effective_user.id)
    await update.effective_message.reply_text("درخواست اتصال QR لغو شد. نشست قبلی تغییری نکرد.")




async def localized_helper_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """متن‌های فارسی معادل فرمان‌های مدیریتی هلپر؛ فرمان‌های / تلگرام انگلیسی می‌مانند."""
    if not update.effective_user or not update.effective_message:
        return
    raw = (update.effective_message.text or "").strip()
    if not raw:
        return

    # These handlers only need context.args; keep the original context untouched.
    class ArgsContext:
        def __init__(self, base, args):
            self._base = base
            self.args = args

        def __getattr__(self, name):
            return getattr(self._base, name)

    match = re.fullmatch(r"(شروع|شروع ربات|پنل|پنل مدیریت|راهنما|راهنمای دستورات|ورود|ورود حساب|لغو|لغو ورود|دوستان|فهرست دوستان|دشمنان|فهرست دشمنان)", raw)
    if match:
        dispatch = {
            "شروع": start, "شروع ربات": start,
            "پنل": panel_command, "پنل مدیریت": panel_command,
            "راهنما": help_command, "راهنمای دستورات": help_command,
            "ورود": login_start, "ورود حساب": login_start,
            "لغو": login_cancel, "لغو ورود": login_cancel,
            "دوستان": friends_command, "فهرست دوستان": friends_command,
            "دشمنان": enemies_command, "فهرست دشمنان": enemies_command,
        }
        return await dispatch[match.group(1)](update, ArgsContext(context, []))

    match = re.fullmatch(r"(?:برچسب|برچسب‌گذاری)\s+(دوست|دشمن)\s+(-?\d+)(?:\s+(.+))?", raw)
    if match:
        label = "friend" if match.group(1) == "دوست" else "enemy"
        args = [label, match.group(2)] + (match.group(3).split() if match.group(3) else [])
        return await label_command(update, ArgsContext(context, args))

    match = re.fullmatch(r"حذف برچسب\s+(-?\d+)", raw)
    if match:
        return await label_remove_command(update, ArgsContext(context, [match.group(1)]))

    match = re.fullmatch(r"(?:هشدار ورود|وضعیت هشدار ورود)\s+(روشن|خاموش|وضعیت)", raw)
    if match:
        action = {"روشن": "on", "خاموش": "off", "وضعیت": "status"}[match.group(1)]
        return await login_alert_command(update, ArgsContext(context, [action]))

    match = re.fullmatch(r"وضعیت گروه\s+(-?\d+)", raw)
    if match:
        return await group_status_command(update, ArgsContext(context, [match.group(1)]))

    match = re.fullmatch(r"ضداسپم\s+(-?\d+)\s+(روشن|خاموش)(?:\s+(\d+)\s+(\d+))?", raw)
    if match:
        mode = "on" if match.group(2) == "روشن" else "off"
        args = [match.group(1), mode]
        if match.group(3):
            args.extend([match.group(3), match.group(4)])
        return await antispam_panel_command(update, ArgsContext(context, args))

    match = re.fullmatch(r"(?:فیلتر واژه|فیلتر کلمات)\s+(-?\d+)\s+(روشن|خاموش)", raw)
    if match:
        mode = "on" if match.group(2) == "روشن" else "off"
        return await wordfilter_panel_command(update, ArgsContext(context, [match.group(1), mode]))

    match = re.fullmatch(r"عضویت اجباری\s+(-?\d+)\s+(روشن|خاموش)(?:\s+(@?[A-Za-z0-9_]{5,32}))?", raw)
    if match:
        mode = "on" if match.group(2) == "روشن" else "off"
        args = [match.group(1), mode]
        if match.group(3):
            args.append(match.group(3))
        return await forcejoin_panel_command(update, ArgsContext(context, args))

    match = re.fullmatch(r"(?:مدیریت واژه|واژه فیلتر|مدیریت فیلتر واژه)\s+(-?\d+)\s+(فهرست|افزودن|حذف|پاکسازی)(?:\s+(.+))?", raw)
    if match:
        action = {"فهرست": "list", "افزودن": "add", "حذف": "delete", "پاکسازی": "clear"}[match.group(2)]
        args = [match.group(1), action] + (match.group(3).split() if match.group(3) else [])
        return await filterword_panel_command(update, ArgsContext(context, args))


def main():
    application = (
        Application.builder()
        .token(settings.BOT_TOKEN)
        .post_init(_cloudflare_post_init)
        .post_shutdown(_cloudflare_post_shutdown)
        .build()
    )
    # Login is QR-only; the helper never receives OTP or 2FA text.
    # Global standby gate must run before all regular handlers.
    application.add_handler(TypeHandler(Update, runtime_gate), group=-1)
    application.add_handler(InlineQueryHandler(inline_panel))
    application.add_handler(CommandHandler("start", start))
    # Accept the owner's shutdown phrase wherever the bot can receive the message.
    application.add_handler(MessageHandler(filters.TEXT & filters.Regex(r"^(?:\.خاموشی|خاموشی)$"), shutdown_command))
    application.add_handler(CommandHandler("panel", panel_command))
    application.add_handler(CommandHandler("login", login_start))
    application.add_handler(CommandHandler("cancel", login_cancel))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("friends", friends_command))
    application.add_handler(CommandHandler("enemies", enemies_command))
    application.add_handler(CommandHandler("label", label_command))
    application.add_handler(CommandHandler("labelremove", label_remove_command))
    application.add_handler(CommandHandler("login_alert", login_alert_command))
    application.add_handler(CommandHandler("group_status", group_status_command))
    application.add_handler(CommandHandler("antispam", antispam_panel_command))
    application.add_handler(CommandHandler("wordfilter", wordfilter_panel_command))
    application.add_handler(CommandHandler("forcejoin", forcejoin_panel_command))
    application.add_handler(CommandHandler("filterword", filterword_panel_command))
    application.add_handler(MessageHandler(
        filters.ChatType.PRIVATE & filters.TEXT & ~filters.COMMAND & filters.Regex(
            r"^(?:شروع|شروع ربات|پنل|پنل مدیریت|راهنما|راهنمای دستورات|ورود|ورود حساب|لغو|لغو ورود|دوستان|فهرست دوستان|دشمنان|فهرست دشمنان|برچسب\s+|برچسب‌گذاری\s+|حذف برچسب\s+|هشدار ورود\s+|وضعیت هشدار ورود\s+|وضعیت گروه\s+|ضداسپم\s+|فیلتر واژه\s+|فیلتر کلمات\s+|عضویت اجباری\s+|مدیریت واژه\s+|مدیریت فیلتر واژه\s+|واژه فیلتر\s+)"
        ),
        localized_helper_command,
    ))
    application.add_handler(MessageHandler(filters.ChatType.PRIVATE & filters.TEXT & ~filters.COMMAND, dashboard_text), group=0)
    application.add_handler(MessageHandler(filters.ChatType.PRIVATE & filters.TEXT & ~filters.COMMAND, ai_key_message), group=1)
    application.add_handler(MessageHandler(
        filters.ChatType.PRIVATE & filters.PHOTO, profile_photo_message
    ))
    application.add_handler(CallbackQueryHandler(button_handler))
    asyncio.run(_refresh_authorized_users())
    logger.info("Helper Bot started...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    asyncio.run(init_db())
    main()
