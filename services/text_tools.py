"""Safe, local-only text utilities for the selfbot command interface."""

import base64
import binascii
import hashlib
import json
import re

MAX_INPUT_CHARS = 6000
MAX_OUTPUT_CHARS = 3500


def _validate_text(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("متن خالی است.")
    if len(value) > MAX_INPUT_CHARS:
        raise ValueError(f"متن نباید بیشتر از {MAX_INPUT_CHARS} نویسه باشد.")
    return value


def encode_base64(value: str) -> str:
    """Encode UTF-8 text as standard Base64."""
    value = _validate_text(value)
    encoded = base64.b64encode(value.encode("utf-8")).decode("ascii")
    if len(encoded) > MAX_OUTPUT_CHARS:
        raise ValueError("خروجی برای ارسال در تلگرام بیش از حد طولانی است.")
    return encoded


def decode_base64(value: str) -> str:
    """Decode strictly validated Base64 and require valid UTF-8 output."""
    value = _validate_text(value)
    compact = re.sub(r"\\s+", "", value)
    try:
        decoded = base64.b64decode(compact, validate=True).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError, ValueError) as exc:
        raise ValueError("رشته Base64 معتبر یا متن UTF-8 قابل‌خواندن نیست.") from exc
    if len(decoded) > MAX_OUTPUT_CHARS:
        raise ValueError("متن رمزگشایی‌شده برای ارسال بیش از حد طولانی است.")
    return decoded


def sha256_text(value: str) -> str:
    """Return the SHA-256 digest of UTF-8 text."""
    value = _validate_text(value)
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def text_statistics(value: str) -> dict:
    """Return basic, privacy-preserving statistics without storing the text."""
    value = _validate_text(value)
    return {
        "characters": len(value),
        "characters_without_spaces": sum(not char.isspace() for char in value),
        "words": len(re.findall(r"\\S+", value)),
        "lines": len(value.splitlines()) or 1,
    }


def pretty_json(value: str) -> str:
    """Validate JSON and return bounded, human-readable formatting."""
    value = _validate_text(value)
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"JSON نامعتبر است؛ خط {exc.lineno}، ستون {exc.colno}: {exc.msg}"
        ) from exc
    formatted = json.dumps(parsed, ensure_ascii=False, indent=2)
    if len(formatted) > MAX_OUTPUT_CHARS:
        raise ValueError("خروجی قالب‌بندی‌شده بیش از حد طولانی است.")
    return formatted
