"""Optional multi-provider AI assistant for the SELFIX selfbot.

API keys are encrypted at rest with Fernet. Set AI_ENCRYPTION_KEY in the
runtime environment before accepting provider keys. The module uses fixed
provider endpoints and never logs request headers or credentials.
"""
from __future__ import annotations

import logging
import asyncio
from typing import Optional

import aiohttp
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import select, delete

from config.settings import settings
from database.db import AsyncSessionLocal
from database.models import AIProviderKey, AISettings, AIConversationMessage

logger = logging.getLogger(__name__)

PROVIDERS = {
    "gemini": {
        "label": "Gemini",
        "model": "gemini-4-hydrogen",
        "kind": "gemini",
    },
    "chatgpt": {
        "label": "ChatGPT",
        "model": "gpt-6-luna",
        "kind": "openai",
        "url": "https://api.openai.com/v1/chat/completions",
    },
    "deepseek": {
        "label": "DeepSeek",
        "model": "deepseek-flash",
        "kind": "openai",
        "url": "https://api.deepseek.com/chat/completions",
    },
    "grok": {
        "label": "Grok",
        "model": "grok-4.7",
        "kind": "openai",
        "url": "https://api.x.ai/v1/chat/completions",
    },
}

SPECIALISTS = {
    "programming": (
        "You are a careful senior software engineering assistant. "
        "Explain assumptions, provide maintainable code, point out security "
        "and compatibility concerns, and never claim code was tested unless it was."
    ),
    "writing": (
        "You are a Persian-first writing editor. Produce clear, audience-appropriate "
        "text and preserve the user's intended meaning."
    ),
    "translation": (
        "You are a professional translator. Preserve meaning, tone, names, and formatting. "
        "If the target language is unclear, ask one concise clarification."
    ),
    "study": (
        "You are a patient educational tutor. Explain concepts step by step, "
        "use age-appropriate language, and help the learner understand rather than merely copy."
    ),
    "general": "You are a helpful general-purpose assistant. Answer clearly and accurately.",
}


class AIConfigurationError(RuntimeError):
    """Raised when AI is not configured safely or completely."""


class AIService:
    HISTORY_LIMIT = 12
    MAX_PROMPT_CHARS = 8000
    REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=45, connect=10)

    def _cipher(self) -> Fernet:
        key = (settings.AI_ENCRYPTION_KEY or "").strip()
        if not key:
            raise AIConfigurationError(
                "AI_ENCRYPTION_KEY در محیط برنامه تنظیم نشده است؛ ابتدا کلید رمزنگاری بساز."
            )
        try:
            return Fernet(key.encode("ascii"))
        except (ValueError, UnicodeEncodeError) as exc:
            raise AIConfigurationError("AI_ENCRYPTION_KEY معتبر نیست؛ باید کلید Fernet باشد.") from exc

    @staticmethod
    def normalize_provider(provider: str) -> str:
        value = (provider or "").strip().lower()
        aliases = {"openai": "chatgpt", "gpt": "chatgpt", "xai": "grok"}
        value = aliases.get(value, value)
        if value not in PROVIDERS:
            raise ValueError("مدل نامعتبر است؛ یکی از gemini/chatgpt/deepseek/grok را انتخاب کن.")
        return value

    async def set_provider_key(self, user_id: int, provider: str, api_key: str) -> None:
        provider = self.normalize_provider(provider)
        api_key = (api_key or "").strip()
        if not 10 <= len(api_key) <= 500 or any(ch.isspace() for ch in api_key):
            raise ValueError("فرمت کلید API معتبر نیست.")
        encrypted = self._cipher().encrypt(api_key.encode("utf-8")).decode("ascii")
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(AIProviderKey).where(
                AIProviderKey.user_id == user_id,
                AIProviderKey.provider == provider,
            ))
            row = result.scalar_one_or_none()
            if row is None:
                row = AIProviderKey(user_id=user_id, provider=provider, encrypted_api_key=encrypted)
                session.add(row)
            else:
                row.encrypted_api_key = encrypted
                row.enabled = True

            config_result = await session.execute(select(AISettings).where(AISettings.user_id == user_id))
            config = config_result.scalar_one_or_none()
            if config is None:
                config = AISettings(user_id=user_id, active_provider=provider, enabled=True)
                session.add(config)
            else:
                config.active_provider = provider
                config.enabled = True
            await session.commit()

    @staticmethod
    def _environment_key(provider: str) -> Optional[str]:
        """Read provider credentials from the host secret environment only."""
        env_names = {
            "gemini": "GEMINI_API_KEY",
            "chatgpt": "OPENAI_API_KEY",
            "deepseek": "DEEPSEEK_API_KEY",
            "grok": "XAI_API_KEY",
        }
        name = env_names.get(provider)
        value = getattr(settings, name, None) if name else None
        value = (value or "").strip()
        return value or None

    async def _get_key(self, user_id: int, provider: str) -> Optional[str]:
        # Host-managed secrets take precedence and do not require Fernet/DB storage.
        environment_key = self._environment_key(provider)
        if environment_key:
            return environment_key

        # Backward compatibility for already encrypted credentials from earlier versions.
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(AIProviderKey).where(
                AIProviderKey.user_id == user_id,
                AIProviderKey.provider == provider,
                AIProviderKey.enabled.is_(True),
            ))
            row = result.scalar_one_or_none()
            encrypted = row.encrypted_api_key if row else None
        if not encrypted:
            return None
        try:
            return self._cipher().decrypt(encrypted.encode("ascii")).decode("utf-8")
        except (InvalidToken, ValueError, UnicodeError) as exc:
            logger.error("Stored AI key could not be decrypted for provider %s", provider)
            raise AIConfigurationError("کلید ذخیره‌شده قابل رمزگشایی نیست؛ آن را دوباره ثبت کن.") from exc

    async def set_enabled(self, user_id: int, enabled: bool) -> None:
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(AISettings).where(AISettings.user_id == user_id))
            row = result.scalar_one_or_none()
            if row is None:
                row = AISettings(user_id=user_id, enabled=enabled)
                session.add(row)
            else:
                row.enabled = enabled
            await session.commit()

    async def set_active_provider(self, user_id: int, provider: str) -> None:
        provider = self.normalize_provider(provider)
        if not await self._get_key(user_id, provider):
            raise AIConfigurationError(f"ابتدا کلید API مدل {PROVIDERS[provider]['label']} را از پنل ثبت کن.")
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(AISettings).where(AISettings.user_id == user_id))
            row = result.scalar_one_or_none()
            if row is None:
                row = AISettings(user_id=user_id, active_provider=provider, enabled=True)
                session.add(row)
            else:
                row.active_provider = provider
                row.enabled = True
            await session.commit()

    async def status(self, user_id: int) -> dict:
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(AISettings).where(AISettings.user_id == user_id))
            config = result.scalar_one_or_none()
            keys = (await session.execute(select(AIProviderKey).where(
                AIProviderKey.user_id == user_id,
                AIProviderKey.enabled.is_(True),
            ))).scalars().all()
        active = config.active_provider if config else None
        configured = {row.provider for row in keys}
        configured.update(
            provider for provider in PROVIDERS
            if self._environment_key(provider)
        )
        return {
            "enabled": bool(config and config.enabled),
            "active_provider": active,
            "configured": sorted(configured),
        }

    async def clear_history(self, user_id: int, chat_id: int) -> None:
        async with AsyncSessionLocal() as session:
            await session.execute(delete(AIConversationMessage).where(
                AIConversationMessage.user_id == user_id,
                AIConversationMessage.chat_id == chat_id,
            ))
            await session.commit()

    async def remove_provider(self, user_id: int, provider: str) -> None:
        provider = self.normalize_provider(provider)
        async with AsyncSessionLocal() as session:
            await session.execute(delete(AIProviderKey).where(
                AIProviderKey.user_id == user_id,
                AIProviderKey.provider == provider,
            ))
            config_result = await session.execute(select(AISettings).where(AISettings.user_id == user_id))
            config = config_result.scalar_one_or_none()
            if config and config.active_provider == provider:
                config.active_provider = None
                config.enabled = False
            await session.commit()

    async def _history(self, user_id: int, chat_id: int) -> list[dict]:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(AIConversationMessage)
                .where(
                    AIConversationMessage.user_id == user_id,
                    AIConversationMessage.chat_id == chat_id,
                )
                .order_by(AIConversationMessage.id.desc())
                .limit(self.HISTORY_LIMIT)
            )
            rows = list(reversed(result.scalars().all()))
        return [{"role": row.role, "content": row.content} for row in rows]

    async def _save_turn(self, user_id: int, chat_id: int, prompt: str, answer: str) -> None:
        async with AsyncSessionLocal() as session:
            session.add_all([
                AIConversationMessage(user_id=user_id, chat_id=chat_id, role="user", content=prompt),
                AIConversationMessage(user_id=user_id, chat_id=chat_id, role="assistant", content=answer),
            ])
            await session.commit()
            # Keep only the newest messages for this owner/chat pair.
            rows = (await session.execute(
                select(AIConversationMessage.id)
                .where(
                    AIConversationMessage.user_id == user_id,
                    AIConversationMessage.chat_id == chat_id,
                )
                .order_by(AIConversationMessage.id.desc())
            )).scalars().all()
            stale_ids = rows[self.HISTORY_LIMIT:]
            if stale_ids:
                await session.execute(delete(AIConversationMessage).where(AIConversationMessage.id.in_(stale_ids)))
                await session.commit()

    async def generate(
        self,
        user_id: int,
        chat_id: int,
        prompt: str,
        system_prompt: Optional[str] = None,
    ) -> str:
        prompt = (prompt or "").strip()
        if not prompt or len(prompt) > self.MAX_PROMPT_CHARS:
            raise ValueError("متن درخواست باید بین ۱ تا ۸۰۰۰ نویسه باشد.")
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(AISettings).where(AISettings.user_id == user_id))
            config = result.scalar_one_or_none()
            if not config or not config.enabled or not config.active_provider:
                raise AIConfigurationError("هوش مصنوعی خاموش است یا مدلی تنظیم نشده؛ از پنل هلپر یک مدل را وصل کن.")
            provider = config.active_provider
        api_key = await self._get_key(user_id, provider)
        if not api_key:
            raise AIConfigurationError("کلید API این مدل ثبت نشده است؛ از پنل هلپر دوباره متصلش کن.")
        history = await self._history(user_id, chat_id)
        answer = await self._request(provider, api_key, prompt, history, system_prompt)
        await self._save_turn(user_id, chat_id, prompt, answer)
        return answer

    async def _request(self, provider: str, api_key: str, prompt: str, history: list[dict], system_prompt: Optional[str]) -> str:
        spec = PROVIDERS[provider]
        system = system_prompt or "You are a helpful assistant. Respond in the language used by the user; prefer Persian when appropriate."
        try:
            async with aiohttp.ClientSession(timeout=self.REQUEST_TIMEOUT) as http:
                if spec["kind"] == "gemini":
                    contents = []
                    for item in history:
                        contents.append({
                            "role": "model" if item["role"] == "assistant" else "user",
                            "parts": [{"text": item["content"]}],
                        })
                    contents.append({"role": "user", "parts": [{"text": prompt}]})
                    url = (
                        "https://generativelanguage.googleapis.com/v1beta/models/"
                        + spec["model"] + ":generateContent"
                    )
                    async with http.post(
                        url,
                        headers={"x-goog-api-key": api_key},
                        json={
                            "systemInstruction": {"parts": [{"text": system}]},
                            "contents": contents,
                            "generationConfig": {"temperature": 0.6, "maxOutputTokens": 2048},
                        },
                    ) as response:
                        payload = await response.json(content_type=None)
                        if response.status >= 400:
                            raise RuntimeError(self._provider_error(payload, response.status, api_key))
                        parts = payload.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                        answer = "\n".join(part.get("text", "") for part in parts if part.get("text"))
                else:
                    messages = [{"role": "system", "content": system}]
                    messages.extend(history)
                    messages.append({"role": "user", "content": prompt})
                    async with http.post(
                        spec["url"],
                        headers={"Authorization": "Bearer " + api_key},
                        json={
                            "model": spec["model"],
                            "messages": messages,
                            "temperature": 0.6,
                            **({"max_completion_tokens": 2048} if provider == "chatgpt" else {"max_tokens": 2048}),
                        },
                    ) as response:
                        payload = await response.json(content_type=None)
                        if response.status >= 400:
                            raise RuntimeError(self._provider_error(payload, response.status, api_key))
                        choices = payload.get("choices") or []
                        answer = (choices[0].get("message") or {}).get("content", "") if choices else ""
            answer = (answer or "").strip()
            if not answer:
                raise RuntimeError("مدل پاسخ متنی برنگرداند.")
            return answer[:12000]
        except asyncio.TimeoutError:
            raise RuntimeError("زمان پاسخ سرویس هوش مصنوعی تمام شد؛ دوباره تلاش کن.")
        except aiohttp.ClientError as exc:
            logger.warning("AI provider request failed for %s: %s", provider, type(exc).__name__)
            raise RuntimeError("ارتباط با سرویس هوش مصنوعی برقرار نشد.") from exc

    @staticmethod
    def _provider_error(payload, status: int, api_key: str) -> str:
        message = payload.get("error", {}).get("message") if isinstance(payload, dict) else None
        message = str(message or f"HTTP {status}")
        if api_key:
            message = message.replace(api_key, "[REDACTED]")
        return "خطای سرویس هوش مصنوعی: " + message[:240]
