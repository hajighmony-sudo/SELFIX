const JSON_HEADERS = {
  "content-type": "application/json; charset=utf-8",
  "cache-control": "no-store",
  "x-content-type-options": "nosniff"
};

function json(data, status = 200) {
  return new Response(JSON.stringify(data), { status, headers: JSON_HEADERS });
}

function sameSecret(a, b) {
  if (!a || !b || a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

async function telegram(env, method, payload) {
  const response = await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/${method}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(payload)
  });
  const result = await response.json().catch(() => null);
  if (!response.ok || !result?.ok) {
    throw new Error(`Telegram API request failed: ${method}`);
  }
  return result.result;
}

const button = (text, callback_data) => ({ text, callback_data });
const mainKeyboard = () => ({
  inline_keyboard: [
    [button("👤 پروفایل", "menu_profile")],
    [button("💬 پیام‌رسانی", "menu_messaging")],
    [button("🛡 امنیت", "menu_security"), button("👥 گروه", "menu_group")],
    [button("📥 رسانه", "menu_media"), button("🧰 ابزار", "menu_tools")],
    [button("🤖 هوش مصنوعی AI", "menu_ai")],
    [button("🧠 متخصص", "menu_specialist")],
    [button("🔌 وضعیت اتصال", "self_status")]
  ]
});

const backKeyboard = (target = "back_main") => ({
  inline_keyboard: [[button("🔙 بازگشت", target)]]
});

const sections = {
  menu_profile: {
    title: "👤 بخش پروفایل",
    body: "امکانات تغییر نام، بیو، عکس و ساعت زنده به حساب شخصی تلگرام نیاز دارند. این Worker به‌تنهایی به حساب شخصی دسترسی ندارد."
  },
  menu_messaging: {
    title: "💬 بخش پیام‌رسانی",
    body: "منشی، پاسخ خودکار، سین و ریکت روی حساب شخصی به هسته Telethon و نشست مجاز نیاز دارند؛ این قابلیت‌ها در اجرای Cloudflare-only فعال نیستند."
  },
  menu_security: {
    title: "🛡 بخش امنیت",
    body: "تنظیمات امنیتی حساب شخصی در این نسخه فقط معرفی شده‌اند و هنوز از طریق Worker اجرا نمی‌شوند."
  },
  menu_group: {
    title: "👥 گروه و کانال",
    body: "مدیریت گروه با دسترسی ربات و مجوزهای لازم قابل توسعه است؛ قابلیت‌های وابسته به حساب شخصی در این محیط اجرا نمی‌شوند."
  },
  menu_media: {
    title: "📥 رسانه و دانلود",
    body: "پردازش و دانلود رسانه در نسخه Python انجام می‌شود و در این Worker فعال نیست."
  },
  menu_tools: {
    title: "🧰 جعبه ابزار",
    body: "ابزارهای وابسته به حساب شخصی در هسته Python باقی می‌مانند. وضعیت این Worker را می‌توان از بخش اتصال بررسی کرد."
  },
  menu_specialist: {
    title: "🧠 متخصص",
    body: "پروفایل‌های متخصص پس از اتصال امن سرویس‌دهنده هوش مصنوعی فعال می‌شوند. هیچ کلید API را داخل پیام تلگرام ارسال نکن."
  }
};

async function sendPanel(env, chatId, messageId = null, text = "🎛 پنل اصلی SELFIX") {
  const payload = {
    chat_id: chatId,
    text,
    reply_markup: mainKeyboard()
  };
  if (messageId) {
    payload.message_id = messageId;
    await telegram(env, "editMessageText", payload);
  } else {
    await telegram(env, "sendMessage", payload);
  }
}

async function handleMessage(update, env) {
  const message = update.message;
  if (!message?.from || !message.chat || message.chat.type !== "private") return;
  if (String(message.from.id) !== String(env.OWNER_ID)) {
    await telegram(env, "sendMessage", {
      chat_id: message.chat.id,
      text: "⛔️ دسترسی مجاز نیست."
    });
    return;
  }

  const text = (message.text || "").trim();
  if (/^\/start(?:@\w+)?(?:\s|$)/i.test(text)) {
    await sendPanel(env, message.chat.id, null,
      "سلام. به پنل SELFIX خوش آمدی.\n\nاین نسخه روی Cloudflare Workers اجرا می‌شود.");
    return;
  }
  if (/^\/panel(?:@\w+)?(?:\s|$)/i.test(text) || text === "پنل" || text.includes("پنل")) {
    await sendPanel(env, message.chat.id);
    return;
  }
  if (/^\/status(?:@\w+)?(?:\s|$)/i.test(text)) {
    const row = await env.DB.prepare(
      "SELECT version, state, last_seen FROM selfix_instances WHERE id = 'primary' LIMIT 1"
    ).first();
    const age = row ? Date.now() - Date.parse(row.last_seen) : Infinity;
    const online = Number.isFinite(age) && age >= 0 && age <= 120000;
    await telegram(env, "sendMessage", {
      chat_id: message.chat.id,
      text: online
        ? `🟢 هسته Python آنلاین است\nنسخه: ${row.version}\nآخرین ارتباط: ${row.last_seen}`
        : "🟠 هسته Python متصل نیست. Worker و پنل ربات می‌توانند مستقل از آن پاسخ دهند."
    });
    return;
  }
  if (/^\/help(?:@\w+)?(?:\s|$)/i.test(text)) {
    await telegram(env, "sendMessage", {
      chat_id: message.chat.id,
      text: "دستورات:\n/start یا /panel — نمایش پنل\n/status — وضعیت هسته Python\n/help — راهنما"
    });
  }
}

async function handleCallback(update, env) {
  const query = update.callback_query;
  if (!query?.from || String(query.from.id) !== String(env.OWNER_ID)) {
    if (query?.id) await telegram(env, "answerCallbackQuery", {
      callback_query_id: query.id,
      text: "دسترسی مجاز نیست.",
      show_alert: true
    });
    return;
  }

  if (query.message?.chat?.type !== "private") {
    await telegram(env, "answerCallbackQuery", {
      callback_query_id: query.id,
      text: "پنل فقط در گفتگوی خصوصی در دسترس است.",
      show_alert: true
    });
    return;
  }
  const data = query.data || "";
  const chatId = query.message?.chat?.id;
  const messageId = query.message?.message_id;
  await telegram(env, "answerCallbackQuery", { callback_query_id: query.id });

  if (data === "back_main") {
    await sendPanel(env, chatId, messageId);
    return;
  }
  if (data === "self_status") {
    const row = await env.DB.prepare(
      "SELECT version, state, last_seen FROM selfix_instances WHERE id = 'primary' LIMIT 1"
    ).first();
    const age = row ? Date.now() - Date.parse(row.last_seen) : Infinity;
    const online = Number.isFinite(age) && age >= 0 && age <= 120000;
    const status = online
      ? `🟢 هسته Python آنلاین است\nنسخه: ${row.version}\nآخرین ارتباط: ${row.last_seen}`
      : "🟠 هسته Python آفلاین است یا هنوز heartbeat نفرستاده است.";
    await telegram(env, "editMessageText", {
      chat_id: chatId,
      message_id: messageId,
      text: status + "\n\nاتصال حساب شخصی از طریق Cloudflare Workers ممکن نیست؛ برای آن به API_ID، API_HASH و میزبان سازگار با Telethon نیاز است.",
      reply_markup: backKeyboard()
    });
    return;
  }
  if (data === "menu_ai") {
    await telegram(env, "editMessageText", {
      chat_id: chatId,
      message_id: messageId,
      text: "🤖 هوش مصنوعی AI\n\nارائه‌دهنده را انتخاب کن. اتصال واقعی هر سرویس پس از پیکربندی امن کلید API در محیط Worker انجام می‌شود؛ کلید را در چت نفرست.",
      reply_markup: {
        inline_keyboard: [
          [button("✨ Gemini", "ai_gemini")],
          [button("🤖 ChatGPT", "ai_chatgpt")],
          [button("🧠 DeepSeek", "ai_deepseek")],
          [button("🔙 بازگشت", "back_main")]
        ]
      }
    });
    return;
  }
  if (data.startsWith("ai_")) {
    const providers = { ai_gemini: "Gemini", ai_chatgpt: "ChatGPT", ai_deepseek: "DeepSeek" };
    const provider = providers[data];
    if (!provider) return;
    await env.DB.prepare(
      "INSERT INTO selfix_bot_preferences (owner_id, ai_provider, updated_at) VALUES (?, ?, ?) ON CONFLICT(owner_id) DO UPDATE SET ai_provider=excluded.ai_provider, updated_at=excluded.updated_at"
    ).bind(String(query.from.id), provider, new Date().toISOString()).run();
    await telegram(env, "editMessageText", {
      chat_id: chatId,
      message_id: messageId,
      text: `انتخاب ${provider} در تنظیمات پنل ذخیره شد؛ اتصال اجرایی این سرویس در نسخه Cloudflare هنوز پیکربندی نشده است. کلید API را در پیام تلگرام ارسال نکن.`,
      reply_markup: backKeyboard("menu_ai")
    });
    return;
  }

  const section = sections[data];
  if (section) {
    await telegram(env, "editMessageText", {
      chat_id: chatId,
      message_id: messageId,
      text: section.title + "\n\n" + section.body,
      reply_markup: backKeyboard()
    });
  }
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === "GET" && url.pathname === "/health") {
      return json({ service: "SELFIX Telegram Worker", status: "ok" });
    }
    if (request.method !== "POST" || url.pathname !== "/telegram/webhook") {
      return json({ error: "not_found" }, 404);
    }
    const supplied = request.headers.get("X-Telegram-Bot-Api-Secret-Token") || "";
    if (!sameSecret(supplied, env.TELEGRAM_WEBHOOK_SECRET)) {
      return json({ error: "unauthorized" }, 401);
    }
    if (!env.BOT_TOKEN || !env.OWNER_ID || !env.DB) {
      return json({ error: "worker_not_configured" }, 503);
    }

    let update;
    try {
      const raw = await request.text();
      if (raw.length > 256_000) return json({ error: "payload_too_large" }, 413);
      update = JSON.parse(raw);
    } catch {
      return json({ error: "invalid_json" }, 400);
    }

    try {
      if (Number.isInteger(update.update_id)) {
        const previous = await env.DB.prepare(
          "SELECT update_id FROM selfix_bot_updates WHERE update_id = ? LIMIT 1"
        ).bind(update.update_id).first();
        if (previous) return json({ ok: true, duplicate: true });
      }

      if (update.message) await handleMessage(update, env);
      else if (update.callback_query) await handleCallback(update, env);

      if (Number.isInteger(update.update_id)) {
        await env.DB.prepare(
          "INSERT OR IGNORE INTO selfix_bot_updates (update_id, processed_at) VALUES (?, ?)"
        ).bind(update.update_id, new Date().toISOString()).run();
      }
      return json({ ok: true });
    } catch {
      // Do not return credentials, Telegram response bodies or message contents in logs.
      return json({ error: "processing_failed" }, 500);
    }
  }
};
