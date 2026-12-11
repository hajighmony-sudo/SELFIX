"""Owner-scoped Telegram device/session management using the saved user session."""
from __future__ import annotations

from telethon import TelegramClient, functions
from telethon.sessions import StringSession


class DeviceManagerError(RuntimeError):
    """Raised when the saved Telegram session cannot manage authorizations."""


async def _run(session_string: str, api_id: int, api_hash: str, action):
    if not session_string:
        raise DeviceManagerError("نشست ذخیره‌شده‌ای برای حساب وجود ندارد.")
    if not api_id or not api_hash:
        raise DeviceManagerError("API_ID و API_HASH باید یک‌بار در تنظیمات خصوصی میزبان تعریف شوند.")

    client = TelegramClient(StringSession(session_string), api_id, api_hash)
    try:
        await client.connect()
        if not await client.is_user_authorized():
            raise DeviceManagerError("نشست ذخیره‌شده دیگر معتبر نیست؛ دوباره /login را اجرا کن.")
        return await action(client)
    finally:
        if client.is_connected():
            await client.disconnect()


async def list_authorizations(session_string: str, api_id: int, api_hash: str):
    """Return Telegram's current authorization list; never return session keys."""
    async def action(client):
        result = await client(functions.account.GetAuthorizationsRequest())
        return list(result.authorizations)

    return await _run(session_string, api_id, api_hash, action)


async def revoke_authorization(
    session_string: str, api_id: int, api_hash: str, authorization_hash: int
):
    """Revoke one non-current authorization after checking it is not the active session."""
    async def action(client):
        result = await client(functions.account.GetAuthorizationsRequest())
        target = next(
            (item for item in result.authorizations if int(item.hash) == int(authorization_hash)),
            None,
        )
        if target is None:
            raise DeviceManagerError("این نشست دیگر در فهرست فعال‌ها وجود ندارد.")
        if bool(getattr(target, "current", False)):
            raise DeviceManagerError("نشست فعلی SELFIX از این گزینه قابل قطع نیست.")
        return await client(
            functions.account.ResetAuthorizationRequest(hash=int(authorization_hash))
        )

    return await _run(session_string, api_id, api_hash, action)


async def set_authorization_flags(
    session_string: str,
    api_id: int,
    api_hash: str,
    authorization_hash: int,
    *,
    encrypted_requests_disabled: bool,
    call_requests_disabled: bool,
):
    """Update secret-chat and call permissions for one known authorization."""
    async def action(client):
        result = await client(functions.account.GetAuthorizationsRequest())
        if not any(int(item.hash) == int(authorization_hash) for item in result.authorizations):
            raise DeviceManagerError("این نشست دیگر در فهرست فعال‌ها وجود ندارد.")
        return await client(
            functions.account.ChangeAuthorizationSettingsRequest(
                hash=int(authorization_hash),
                encrypted_requests_disabled=bool(encrypted_requests_disabled),
                call_requests_disabled=bool(call_requests_disabled),
            )
        )

    return await _run(session_string, api_id, api_hash, action)


async def revoke_other_authorizations(session_string: str, api_id: int, api_hash: str):
    """Keep only the SELFIX session used for this request and terminate all others."""
    async def action(client):
        return await client(functions.auth.ResetAuthorizationsRequest())

    return await _run(session_string, api_id, api_hash, action)
