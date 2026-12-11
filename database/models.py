from sqlalchemy import Column, Integer, String, Boolean, Text, DateTime, ForeignKey, BigInteger, UniqueConstraint
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.sql import func
from datetime import datetime

Base = declarative_base()


class UserSettings(Base):
    __tablename__ = "user_settings"

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, unique=True, index=True, nullable=False)

    # Profile
    clock_enabled = Column(Boolean, default=False)
    clock_in_name = Column(Boolean, default=True)
    clock_in_bio = Column(Boolean, default=False)
    clock_format = Column(String(50), default="%H:%M")
    timezone = Column(String(64), default="Asia/Tehran")
    original_first_name = Column(String(128), nullable=True)
    original_bio = Column(Text, nullable=True)

    # Secretary
    secretary_enabled = Column(Boolean, default=False)
    secretary_text = Column(Text, default="سلام، فعلاً آنلاین نیستم. پیام بذارید بعداً جواب می‌دم 🌟")
    secretary_delay = Column(Integer, default=10)
    secretary_only_offline = Column(Boolean, default=True)

    # Auto Seen
    auto_seen_enabled = Column(Boolean, default=False)

    # Always Online
    always_online = Column(Boolean, default=False)

    # Text mode
    text_format = Column(String(20), default="normal")

    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())


class AutoReply(Base):
    __tablename__ = "auto_replies"

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, index=True, nullable=False)
    keyword = Column(String(255), nullable=False)
    reply_text = Column(Text, nullable=False)
    match_type = Column(String(20), default="contains")
    enabled = Column(Boolean, default=True)
    created_at = Column(DateTime, default=func.now())


class AutoReact(Base):
    __tablename__ = "auto_reacts"

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, index=True, nullable=False)
    emoji = Column(String(50), nullable=False)
    enabled = Column(Boolean, default=True)
    created_at = Column(DateTime, default=func.now())


class ActionStatus(Base):
    __tablename__ = "action_status"

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, unique=True, index=True, nullable=False)
    action_type = Column(String(30), default="none")
    enabled = Column(Boolean, default=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())


class SessionData(Base):
    __tablename__ = "sessions"

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, unique=True, index=True, nullable=False)
    phone = Column(String(20), nullable=True)
    session_string = Column(Text, nullable=True)
    is_active = Column(Boolean, default=False)
    created_at = Column(DateTime, default=func.now())
    last_active = Column(DateTime, default=func.now(), onupdate=func.now())


class ChatGuard(Base):
    __tablename__ = "chat_guard"

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, unique=True, index=True, nullable=False)
    enabled = Column(Boolean, default=False)
    log_deleted = Column(Boolean, default=True)
    log_edited = Column(Boolean, default=True)
    log_timed_media = Column(Boolean, default=True)
    created_at = Column(DateTime, default=func.now())


class LockSettings(Base):
    __tablename__ = "lock_settings"

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, index=True, nullable=False)
    chat_id = Column(BigInteger, index=True, nullable=False)
    lock_link = Column(Boolean, default=False)
    lock_username = Column(Boolean, default=False)
    lock_photo = Column(Boolean, default=False)
    lock_reply = Column(Boolean, default=False)
    lock_sticker = Column(Boolean, default=False)
    lock_gif = Column(Boolean, default=False)
    lock_forward = Column(Boolean, default=False)
    lock_pv = Column(Boolean, default=False)
    created_at = Column(DateTime, default=func.now())


class SilenceList(Base):
    __tablename__ = "silence_list"

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, index=True, nullable=False)
    target_id = Column(BigInteger, index=True, nullable=False)
    target_name = Column(String(128), nullable=True)
    created_at = Column(DateTime, default=func.now())


class SpyList(Base):
    __tablename__ = "spy_list"

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, index=True, nullable=False)
    target_id = Column(BigInteger, index=True, nullable=False)
    target_name = Column(String(128), nullable=True)
    note = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=func.now())

class ContactLabel(Base):
    __tablename__ = 'contact_labels'
    __table_args__ = (UniqueConstraint('user_id', 'target_id', name='uq_contact_label_owner_target'),)
    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, index=True, nullable=False)
    target_id = Column(BigInteger, index=True, nullable=False)
    target_name = Column(String(128), nullable=True)
    label = Column(String(12), nullable=False)
    created_at = Column(DateTime, default=func.now())

class GroupSettings(Base):
    __tablename__ = "group_settings"

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, index=True, nullable=False)
    chat_id = Column(BigInteger, index=True, nullable=False)
    anti_spam = Column(Boolean, default=False)
    force_join = Column(Boolean, default=False)
    force_join_channel = Column(String(64), nullable=True)
    word_filter = Column(Boolean, default=False)
    created_at = Column(DateTime, default=func.now())


class GroupAntiSpamConfig(Base):
    """Persistent per-chat anti-spam thresholds."""
    __tablename__ = "group_anti_spam_config"
    __table_args__ = (UniqueConstraint("user_id", "chat_id", name="uq_antispam_user_chat"),)

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, index=True, nullable=False)
    chat_id = Column(BigInteger, index=True, nullable=False)
    max_messages = Column(Integer, nullable=False, default=5)
    window_seconds = Column(Integer, nullable=False, default=6)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())


class FilteredWord(Base):
    __tablename__ = "filtered_words"

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, index=True, nullable=False)
    chat_id = Column(BigInteger, index=True, nullable=True)
    word = Column(String(100), nullable=False)
    created_at = Column(DateTime, default=func.now())


class AutomationSettings(Base):
    """Master switches for per-user automation features."""
    __tablename__ = "automation_settings"

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, unique=True, index=True, nullable=False)
    auto_reply_enabled = Column(Boolean, default=True, nullable=False)
    auto_react_enabled = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())


class AISettings(Base):
    """Owner-controlled AI feature switch and active provider."""
    __tablename__ = "ai_settings"

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, unique=True, index=True, nullable=False)
    active_provider = Column(String(24), nullable=True)
    enabled = Column(Boolean, default=False, nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())


class AIProviderKey(Base):
    """Encrypted provider API credentials; plaintext keys are never persisted."""
    __tablename__ = "ai_provider_keys"
    __table_args__ = (UniqueConstraint("user_id", "provider", name="uq_ai_user_provider"),)

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, index=True, nullable=False)
    provider = Column(String(24), nullable=False)
    encrypted_api_key = Column(Text, nullable=False)
    enabled = Column(Boolean, default=True, nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())


class AIConversationMessage(Base):
    """Short, owner-scoped conversation history for each Telegram chat."""
    __tablename__ = "ai_conversation_messages"

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, index=True, nullable=False)
    chat_id = Column(BigInteger, index=True, nullable=False)
    role = Column(String(16), nullable=False)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=func.now())


class LoginAlertSettings(Base):
    """Owner-controlled notifications for newly authorized Telegram sessions."""
    __tablename__ = "login_alert_settings"

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, unique=True, index=True, nullable=False)
    enabled = Column(Boolean, default=True, nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())


class UtilityTimer(Base):
    """Owner-scoped reminders delivered to the chat where they were created."""
    __tablename__ = "utility_timers"
    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_utility_timer_owner_name"),)

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, index=True, nullable=False)
    chat_id = Column(BigInteger, nullable=False)
    name = Column(String(80), nullable=False)
    due_at = Column(DateTime, index=True, nullable=False)
    created_at = Column(DateTime, default=func.now())

class SelfbotTask(Base):
    """Durable owner-scoped tasks submitted by the helper and executed by the live selfbot."""
    __tablename__ = "selfbot_tasks"

    id = Column(Integer, primary_key=True)
    owner_id = Column(BigInteger, index=True, nullable=False)
    chat_id = Column(BigInteger, index=True, nullable=False)
    task_type = Column(String(40), nullable=False)
    payload = Column(Text, nullable=False, default="{}")
    status = Column(String(16), nullable=False, default="pending", index=True)
    result = Column(Text, nullable=True)
    created_at = Column(DateTime, default=func.now(), index=True)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())



class AuthorizedSelfbotUser(Base):
    """Owner-granted access to one isolated personal Telegram self account."""
    __tablename__ = "authorized_selfbot_users"

    user_id = Column(BigInteger, primary_key=True, index=True, nullable=False)
    granted_by = Column(BigInteger, nullable=False)
    enabled = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=func.now())


class RuntimeControl(Base):
    """Singleton switch shared by the helper bot and selfbot processes."""

    __tablename__ = "runtime_control"

    id = Column(Integer, primary_key=True, default=1)
    enabled = Column(Boolean, default=True, nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())


class UserRuntimeControl(Base):
    """Per-Telegram-account enable switch; the global RuntimeControl remains a kill switch."""
    __tablename__ = "user_runtime_controls"

    user_id = Column(BigInteger, primary_key=True, index=True, nullable=False)
    enabled = Column(Boolean, default=True, nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
