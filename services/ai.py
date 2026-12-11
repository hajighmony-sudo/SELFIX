"""Encrypted multi-provider AI service for SELFix."""
import asyncio
import json

import aiohttp
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import delete, select

from config.settings import settings
from database.db import AsyncSessionLocal
from database.models import AIChatMessage, AIProviderKey


PROVIDERS = {
    "gemini": {
        "label": "Gemini",
        "url": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        "model": settings.GEMINI_MODEL,
    },
    "openai": {
        "label": "ChatGPT",
        "url": "https://api.openai.com/v1/chat/completions",
        "model": settings.OPENAI_MODEL,
    },
    "deepseek": {
        "label": "DeepSeek",
        "url": "https://api.deepseek.com/chat/completions",
        "model": settings.DEEPSEEK_MODEL,
    },
    "grok": {
        "label": "Grok",
        "url": "https://api.x.ai/v1/chat/completions",
        "model": settings.GROK_MODEL,
    },
}

SPECIALIST_PROMPTS = {
    "general": (
        "You are a clear, careful assistant. Prefer Persian when the user writes "
        "Persian. Be accurate, state uncertainty, and do not invent facts."
    ),
    "programming": (
        "You are a software engineering mentor. Explain solutions in practical "
        "steps, provide maintainable code, note assumptions and edge cases, and "
        "never claim code was executed unless it actually was."
    ),
    "translation": (
        "You are a professional translator. Preserve meaning, tone, names and "
        "formatting. Unless asked otherwise, return the translation without extra commentary."
    ),
    "writing": (
        "You are a professional editor and writing specialist. Produce clear, "
        "well-structured writing that follows the requested audience and tone."
    ),
    "teacher": (
        "You are a patient educational tutor. Explain concepts progressively, "
        "use age-appropriate language, and help the learner understand."
    ),
    "analysis": (
        "You are an analytical assistant. Separate evidence from assumptions, "
        "consider alternatives, and make uncertainty explicit."
    ),
}

SPECIALIST_ALIASES = {
    "عمومی": "general",
    "general": "general",
    "برنامه نویسی": "programming",
    "کدنویسی": "programming",
    "programming": "programming",
    "ترجمه": "translation",
    "مترجم": "translation",
    "translation": "translation",
    "نویسندگی": "writing",
    "نویسنده": "writing",
    "writing": "writing",
    "آموزشی": "teacher",
    "معلم": "teacher",
    "teacher": "teacher",
    "تحلیل": "analysis",
    "تحلیلگر": "analysis",
    "analysis": "analysis",
}


class AIService:
    @staticmethod
    def _cipher():
        key = settings.AI_ENCRYPTION_KEY
        if not key:
            raise RuntimeError(
                "AI_ENCRYPTION_KEY تنظیم نشده است. ابتدا آن را در فایل .env بساز."
            )
        try:
            return Fernet(key.encode("utf-8"))
        except (TypeError, ValueError):
            raise RuntimeError("AI_ENCRYPTION_KEY معتبر نیست.")

    @staticmethod
    def provider_label(provider):
        return PROVIDERS.get(provider, {}).get("label", provider)

    @staticmethod
    def normalize_specialist(name):
        normalized = (name or "general").strip().lower()
        normalized = normalized.replace("ي", "ی").replace("ك", "ک")
        normalized = normalized.replace("\u200c", " ")
        return SPECIALIST_ALIASES.get(normalized, "general")

    @classmethod
    async def has_provider(cls, user_id, provider):
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(AIProviderKey.id).where(
                    AIProviderKey.user_id == user_id,
                    AIProviderKey.provider == provider,
                )
            )
            return result.scalar_one_or_none() is not None

    @classmethod
    async def select_provider(cls, user_id, provider):
        if provider not in PROVIDERS:
            return False
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(AIProviderKey).where(
                    AIProviderKey.user_id == user_id,
                    AIProviderKey.provider == provider,
                )
            )
            selected = result.scalar_one_or_none()
            if selected is None:
                return False
            rows = await db.execute(
                select(AIProviderKey).where(AIProviderKey.user_id == user_id)
            )
            for row in rows.scalars():
                row.is_active = row.provider == provider
            await db.commit()
            return True

    @classmethod
    async def save_api_key(cls, user_id, provider, api_key):
        if provider not in PROVIDERS:
            raise ValueError("ارائه‌دهنده‌ی انتخاب‌شده پشتیبانی نمی‌شود.")
        api_key = (api_key or "").strip()
        if len(api_key) < 12 or any(char.isspace() for char in api_key):
            raise ValueError("فرمت کلید API معتبر به نظر نمی‌رسد؛ دوباره ارسال کن.")
        encrypted = cls._cipher().encrypt(api_key.encode("utf-8")).decode("ascii")
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(AIProviderKey).where(
                    AIProviderKey.user_id == user_id,
                    AIProviderKey.provider == provider,
                )
            )
            current = result.scalar_one_or_none()
            rows = await db.execute(
                select(AIProviderKey).where(AIProviderKey.user_id == user_id)
            )
            for row in rows.scalars():
                row.is_active = False
            if current is None:
                current = AIProviderKey(
                    user_id=user_id,
                    provider=provider,
                    encrypted_api_key=encrypted,
                    model=PROVIDERS[provider]["model"],
                    is_active=True,
                )
                db.add(current)
            else:
                current.encrypted_api_key = encrypted
                current.model = PROVIDERS[provider]["model"]
                current.is_active = True
            await db.commit()

    @classmethod
    async def status(cls, user_id):
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(AIProviderKey).where(AIProviderKey.user_id == user_id)
            )
            rows = list(result.scalars())
        if not rows:
            return (
                "🤖 وضعیت هوش مصنوعی\n"
                "هنوز هیچ ارائه‌دهنده‌ای تنظیم نشده است."
            )
        lines = ["🤖 وضعیت هوش مصنوعی"]
        for provider in PROVIDERS:
            row = next((item for item in rows if item.provider == provider), None)
            state = "✅ تنظیم شده" if row else "⚪️ تنظیم‌نشده"
            marker = " ← فعال" if row and row.is_active else ""
            lines.append(f"• {cls.provider_label(provider)}: {state}{marker}")
        return "\n".join(lines)

    @classmethod
    async def clear_history(cls, user_id, chat_id):
        async with AsyncSessionLocal() as db:
            await db.execute(
                delete(AIChatMessage).where(
                    AIChatMessage.user_id == user_id,
                    AIChatMessage.chat_id == chat_id,
                )
            )
            await db.commit()

    @classmethod
    async def ask(cls, user_id, chat_id, prompt, specialist="general"):
        prompt = (prompt or "").strip()
        if not prompt:
            raise ValueError("متن پرسش خالی است.")
        if len(prompt) > 12000:
            raise ValueError("متن پرسش بیش از حد طولانی است؛ آن را کوتاه‌تر کن.")

        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(AIProviderKey).where(
                    AIProviderKey.user_id == user_id,
                    AIProviderKey.is_active.is_(True),
                )
            )
            provider_row = result.scalar_one_or_none()
            if provider_row is None:
                raise RuntimeError(
                    "هیچ API فعالی تنظیم نشده است. از پنل هلپر بخش هوش مصنوعی را باز کن."
                )
            history_result = await db.execute(
                select(AIChatMessage)
                .where(
                    AIChatMessage.user_id == user_id,
                    AIChatMessage.chat_id == chat_id,
                )
                .order_by(AIChatMessage.id.desc())
                .limit(12)
            )
            history = list(reversed(list(history_result.scalars())))
            provider = provider_row.provider
            model = provider_row.model
            encrypted_key = provider_row.encrypted_api_key

        provider_info = PROVIDERS.get(provider)
        if not provider_info:
            raise RuntimeError("ارائه‌دهنده‌ی ذخیره‌شده شناخته نشد.")
        try:
            api_key = cls._cipher().decrypt(
                encrypted_key.encode("ascii")
            ).decode("utf-8")
        except InvalidToken:
            raise RuntimeError(
                "کلید رمزنگاری تغییر کرده است؛ AI_ENCRYPTION_KEY قبلی را برگردان."
            )

        mode = cls.normalize_specialist(specialist)
        messages = [{"role": "system", "content": SPECIALIST_PROMPTS[mode]}]
        messages.extend(
            {"role": item.role, "content": item.content}
            for item in history
            if item.role in ("user", "assistant")
        )
        messages.append({"role": "user", "content": prompt})
        payload = {
            "model": model or provider_info["model"],
            "messages": messages,
            "max_tokens": 1200,
            "temperature": 0.4,
        }
        timeout = aiohttp.ClientTimeout(total=75, connect=15)
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        try:
            async with aiohttp.ClientSession(timeout=timeout) as http:
                async with http.post(
                    provider_info["url"], headers=headers, json=payload
                ) as response:
                    raw = await response.text()
                    try:
                        data = json.loads(raw)
                    except json.JSONDecodeError:
                        data = {}
                    if response.status >= 400:
                        error = data.get("error", {}) if isinstance(data, dict) else {}
                        detail = (
                            error.get("message")
                            if isinstance(error, dict)
                            else str(error)
                        ) or f"HTTP {response.status}"
                        raise RuntimeError(
                            f"خطای {cls.provider_label(provider)}: {str(detail)[:240]}"
                        )
        except asyncio.TimeoutError:
            raise RuntimeError("پاسخ سرویس هوش مصنوعی دیر رسید؛ دوباره امتحان کن.")
        except aiohttp.ClientError:
            raise RuntimeError("ارتباط شبکه با سرویس هوش مصنوعی برقرار نشد.")

        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise RuntimeError("پاسخ سرویس قابل‌خواندن نبود؛ مدل یا تنظیمات API را بررسی کن.")
        if isinstance(content, list):
            content = "\n".join(
                part.get("text", "")
                for part in content
                if isinstance(part, dict)
            )
        answer = str(content or "").strip()
        if not answer:
            raise RuntimeError("مدل پاسخ متنی برنگرداند.")

        async with AsyncSessionLocal() as db:
            db.add_all([
                AIChatMessage(
                    user_id=user_id, chat_id=chat_id, role="user", content=prompt
                ),
                AIChatMessage(
                    user_id=user_id, chat_id=chat_id, role="assistant", content=answer
                ),
            ])
            await db.flush()
            keep_result = await db.execute(
                select(AIChatMessage.id)
                .where(
                    AIChatMessage.user_id == user_id,
                    AIChatMessage.chat_id == chat_id,
                )
                .order_by(AIChatMessage.id.desc())
                .limit(12)
            )
            keep_ids = [row[0] for row in keep_result.all()]
            if keep_ids:
                await db.execute(
                    delete(AIChatMessage).where(
                        AIChatMessage.user_id == user_id,
                        AIChatMessage.chat_id == chat_id,
                        AIChatMessage.id.notin_(keep_ids),
                    )
                )
            await db.commit()
        return answer
