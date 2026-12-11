const JSON_HEADERS = {"content-type":"application/json; charset=utf-8","cache-control":"no-store","x-content-type-options":"nosniff"};
function json(data,status=200){return new Response(JSON.stringify(data),{status,headers:JSON_HEADERS});}
function sameSecret(a,b){if(!a||!b||a.length!==b.length)return false;let d=0;for(let i=0;i<a.length;i++)d|=a.charCodeAt(i)^b.charCodeAt(i);return d===0;}
async function tg(env,method,payload){const r=await fetch("https://api.telegram.org/bot"+env.BOT_TOKEN+"/"+method,{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify(payload)});const j=await r.json().catch(()=>null);if(!r.ok||!j?.ok)throw new Error("Telegram API failed: "+method);return j.result;}
const b=(text,data,style="primary")=>({text,callback_data:data,style});
const kb=(rows)=>({inline_keyboard:rows});
const back=(to="main")=>kb([[b("↩️ بازگشت","nav:"+to,"danger")]]);
const main=()=>kb([[b("👤 پروفایل","nav:profile"),b("💬 پیام‌رسانی","nav:messaging")],[b("🛡 امنیت و حفاظت","nav:security"),b("👥 گروه و کانال","nav:groups")],[b("📥 رسانه و دانلود","nav:media"),b("🧰 جعبه ابزار","nav:tools")],[b("🤖 هوش مصنوعی AI","nav:ai")],[b("💎 اختصاصی VTR","nav:vtr")],[b("ℹ️ راهنما و وضعیت","nav:help")]]);
const menus={
 profile:{title:"👤 پروفایل",rows:[[b("🕒 ساعت و منطقه زمانی","profile:clock"),b("📝 متن معرفی پنل","profile:bio")],[b("🎨 ظاهر پنل","profile:theme")],[b("↩️ بازگشت","nav:main")]],body:"تنظیمات نمایشی پنل ربات. تغییر نام، عکس یا بیوی حساب شخصی با Bot API امکان‌پذیر نیست."},
 messaging:{title:"💬 پیام‌رسانی",rows:[[b("🤖 پاسخ‌گوی خودکار","msg:auto"),b("📜 منشی و پیام غیبت","msg:away")],[b("🔑 پاسخ کلمه‌ای","msg:rules"),b("🧹 پاک‌سازی قوانین","msg:clear")],[b("↩️ بازگشت","nav:main")]],body:"پاسخ‌گویی فقط در گفتگوهایی انجام می‌شود که پیام به ربات برسد؛ ربات به پیام‌های خصوصی دیگران دسترسی عمومی ندارد."},
 security:{title:"🛡 امنیت و حفاظت",rows:[[b("🚫 ضدلینک","sec:links"),b("⏱ ضداسپم","sec:spam")],[b("🔤 فیلتر واژه","sec:words"),b("🔇 سکوت گروه","sec:quiet")],[b("↩️ بازگشت","nav:main")]],body:"این تنظیمات در گروه‌هایی اجرا می‌شوند که ربات در آن‌ها عضو و دارای دسترسی مدیریتی لازم باشد."},
 groups:{title:"👥 گروه و کانال",rows:[[b("👋 خوش‌آمدگویی","grp:welcome"),b("📢 پیام ورود/خروج","grp:join")],[b("📌 قوانین گروه","grp:rules"),b("📊 گزارش گروه","grp:report")],[b("↩️ بازگشت","nav:main")]],body:"برای مدیریت اعضا، ربات را مدیر گروه کن و فقط مجوزهای موردنیاز را بده."},
 media:{title:"📥 رسانه و دانلود",rows:[[b("🖼 دریافت اطلاعات فایل","media:file"),b("📝 تبدیل متن","media:text")],[b("↩️ بازگشت","nav:main")]],body:"ربات می‌تواند فایل‌هایی را که برایش ارسال می‌کنی بررسی کند؛ دانلود از سایت‌های ثالث به سرویس جداگانه و مجاز نیاز دارد."},
 tools:{title:"🧰 جعبه ابزار",rows:[[b("🧮 ماشین‌حساب","tool:calc"),b("🔎 شناسه چت","tool:id")],[b("📈 وضعیت سرویس","tool:status")],[b("↩️ بازگشت","nav:main")]],body:"ابزارهای داخلی فعال هستند."},
 ai:{title:"🤖 هوش مصنوعی",rows:[[b("✨ Gemini","ai:gemini"),b("🧠 DeepSeek","ai:deepseek")],[b("🤖 ChatGPT","ai:openai")],[b("↩️ بازگشت","nav:main")]],body:"برای پاسخ واقعی، کلید سرویس‌دهنده باید به‌صورت Secret در تنظیمات Worker تعریف شود؛ هرگز آن را در چت نفرست."},
 vtr:{title:"💎 اختصاصی VTR",rows:[[b("📋 مشخصات نسخه","vtr:about"),b("🧪 آزمایش اتصال","tool:status")],[b("↩️ بازگشت","nav:main")]],body:"بخش اختصاصی پنل."}
};
async function panel(env,chatId,messageId=null,title="SELFIX | پنل مدیریت"){
 const p={chat_id:chatId,text:title+"\n\nیک بخش را انتخاب کن. تنظیمات ذخیره می‌شوند و قابلیت‌های گروهی به مجوزهای ربات وابسته‌اند.",reply_markup:main()};
 if(messageId){p.message_id=messageId;await tg(env,"editMessageText",p);}else await tg(env,"sendMessage",p);
}
async function showMenu(env,chatId,messageId,key){
 const m=menus[key];if(!m)return;
 await tg(env,"editMessageText",{chat_id:chatId,message_id:messageId,text:m.title+"\n\n"+m.body,reply_markup:kb([[b("🟢 "+m.title,"noop","success")],...m.rows])});
}
async function setting(env,chatId,key,defaultValue="0"){const r=await env.DB.prepare("SELECT value FROM selfix_settings WHERE chat_id=? AND key=?").bind(String(chatId),key).first();return r?.value??defaultValue;}
async function setSetting(env,chatId,key,value){await env.DB.prepare("INSERT INTO selfix_settings(chat_id,key,value,updated_at) VALUES(?,?,?,?) ON CONFLICT(chat_id,key) DO UPDATE SET value=excluded.value,updated_at=excluded.updated_at").bind(String(chatId),key,String(value),new Date().toISOString()).run();}
async function toggle(env,chatId,key){const v=await setting(env,chatId,key);const n=v==="1"?"0":"1";await setSetting(env,chatId,key,n);return n;}
async function owner(update,env){return String(update.from?.id||"")===String(env.OWNER_ID);}
async function send(env,chatId,text,extra={}){return tg(env,"sendMessage",{chat_id:chatId,text,...extra});}
async function aiReply(env,provider,prompt){
 const config={gemini:{key:env.GEMINI_API_KEY,url:"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key="},openai:{key:env.OPENAI_API_KEY,url:"https://api.openai.com/v1/chat/completions"},deepseek:{key:env.DEEPSEEK_API_KEY,url:"https://api.deepseek.com/chat/completions"}}[provider];
 if(!config?.key) return "این سرویس هنوز پیکربندی نشده است. مدیر باید کلید آن را در Secrets محیط Worker تنظیم کند.";
 let response;
 if(provider==="gemini"){response=await fetch(config.url+encodeURIComponent(config.key),{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({contents:[{parts:[{text:prompt.slice(0,6000)}]}]})});const j=await response.json();if(!response.ok)throw new Error("AI provider error");return j.candidates?.[0]?.content?.parts?.map(x=>x.text||"").join("\n")||"پاسخی دریافت نشد.";}
 response=await fetch(config.url,{method:"POST",headers:{"content-type":"application/json","authorization":"Bearer "+config.key},body:JSON.stringify({model:provider==="deepseek"?"deepseek-chat":"gpt-4o-mini",messages:[{role:"user",content:prompt.slice(0,6000)}],max_tokens:700})});
 const j=await response.json();if(!response.ok)throw new Error("AI provider error");return j.choices?.[0]?.message?.content||"پاسخی دریافت نشد.";
}
function calculateExpression(source){
 let i=0;
 const ws=()=>{while(/\s/.test(source[i]||""))i++;};
 function expr(){let v=term();for(;;){ws();const op=source[i];if(op!=="+"&&op!=="-")break;i++;const r=term();v=op==="+"?v+r:v-r;}return v;}
 function term(){let v=factor();for(;;){ws();const op=source[i];if(op!=="*"&&op!=="/"&&op!=="%")break;i++;const r=factor();if((op==="/"||op==="%")&&r===0)throw new Error("zero");v=op==="*"?v*r:op==="/"?v/r:v%r;}return v;}
 function factor(){ws();if(source[i]==="+"){i++;return factor();}if(source[i]==="-"){i++;return -factor();}if(source[i]==="("){i++;const v=expr();ws();if(source[i++]!==")")throw new Error("paren");return v;}const start=i;while(/[0-9.]/.test(source[i]||""))i++;if(start===i)throw new Error("number");const n=Number(source.slice(start,i));if(!Number.isFinite(n))throw new Error("number");return n;}
 const value=expr();ws();if(i!==source.length||!Number.isFinite(value))throw new Error("expression");return value;
}

async function handlePrivate(m,env){
 const chat=m.chat.id,txt=(m.text||"").trim(),isOwner=String(m.from.id)===String(env.OWNER_ID);
 if(!isOwner){if(m.chat.type==="private")await send(env,chat,"این ربات در حال حاضر خصوصی و مخصوص مدیر تنظیم شده است.");return;}
 if(/^\/start\b|^\/panel\b|^پنل$/i.test(txt)){await panel(env,chat);return;}
 if(/^\/help\b/i.test(txt)){await send(env,chat,"دستورات: /start /panel /help /id\nبرای باز کردن پنل، «پنل» را بفرست.");return;}
 if(/^\/id\b/i.test(txt)){await send(env,chat,"شناسه گفتگو: "+chat+"\nشناسه کاربر: "+m.from.id);return;}
 if(txt.startsWith("/ai ")){const row=await env.DB.prepare("SELECT value FROM selfix_settings WHERE chat_id=? AND key='ai_provider'").bind(String(chat)).first();const provider=row?.value||"gemini";try{await send(env,chat,await aiReply(env,provider,txt.slice(4)));}catch{await send(env,chat,"ارتباط با سرویس هوش مصنوعی ناموفق بود. تنظیمات کلید و سهمیه را بررسی کن.");}return;}
 const auto=await setting(env,chat,"auto_reply");
 if(auto==="1"&&txt&&!txt.startsWith("/")){const rule=await env.DB.prepare("SELECT reply FROM selfix_keyword_rules WHERE chat_id=? AND keyword=? LIMIT 1").bind(String(chat),txt.toLowerCase()).first();if(rule){await send(env,chat,rule.reply);return;}}
 if(txt.startsWith("/rule ")){const parts=txt.slice(6).split("=",2);if(parts.length===2&&parts[0].trim()&&parts[1].trim()){await env.DB.prepare("INSERT INTO selfix_keyword_rules(chat_id,keyword,reply,created_at) VALUES(?,?,?,?) ON CONFLICT(chat_id,keyword) DO UPDATE SET reply=excluded.reply").bind(String(chat),parts[0].trim().toLowerCase(),parts[1].trim().slice(0,1500),new Date().toISOString()).run();await send(env,chat,"قانون پاسخ‌گویی ذخیره شد.");}else await send(env,chat,"قالب: /rule کلمه = پاسخ");return;}
 if(/^\/rules\b/.test(txt)){const rows=await env.DB.prepare("SELECT keyword FROM selfix_keyword_rules WHERE chat_id=? ORDER BY keyword LIMIT 50").bind(String(chat)).all();await send(env,chat,"قوانین ثبت‌شده:\n"+(rows.results||[]).map(x=>"• "+x.keyword).join("\n"));return;}
 if(txt.startsWith("/calc ")){const expr=txt.slice(6);if(!/^[0-9+\-*/().%\s]+$/.test(expr)||expr.length>100){await send(env,chat,"عبارت ریاضی معتبر نیست.");return;}try{const result=calculateExpression(expr);await send(env,chat,"نتیجه: "+result);}catch{await send(env,chat,"محاسبه انجام نشد.");}return;}
}
async function handleGroup(m,env){
 const chat=m.chat.id,txt=(m.text||"").trim(),key=String(chat);
 const links=await setting(env,"global","anti_links"),spam=await setting(env,"global","anti_spam"),filter=await setting(env,"global","word_filter");
 if(links==="1"&&/(https?:\/\/|t\.me\/|telegram\.me\/)/i.test(txt)){try{await tg(env,"deleteMessage",{chat_id:chat,message_id:m.message_id});}catch{}return;}
 if(filter==="1"){const words=(await setting(env,"global","blocked_words","")).split(",").map(x=>x.trim().toLowerCase()).filter(Boolean);if(words.some(w=>w&&txt.toLowerCase().includes(w))){try{await tg(env,"deleteMessage",{chat_id:chat,message_id:m.message_id});}catch{}return;}}
 if(spam==="1"&&txt.length>0){const now=Date.now();const previous=await env.DB.prepare("SELECT created_at FROM selfix_group_messages WHERE chat_id=? AND user_id=? ORDER BY created_at DESC LIMIT 1").bind(key,String(m.from?.id||0)).first();await env.DB.prepare("INSERT INTO selfix_group_messages(chat_id,user_id,created_at) VALUES(?,?,?)").bind(key,String(m.from?.id||0),new Date(now).toISOString()).run();if(previous&&now-Date.parse(previous.created_at)<1800){try{await tg(env,"deleteMessage",{chat_id:chat,message_id:m.message_id});}catch{}return;}}
 if(m.new_chat_members){const welcome=await setting(env,"global","welcome");if(welcome==="1")await send(env,chat,"خوش آمدید "+m.new_chat_members.map(u=>u.first_name).join("، ")+" 🌱");}
 if(m.left_chat_member&&await setting(env,"global","welcome")==="1")await send(env,chat,"یکی از اعضا گروه را ترک کرد.");
}
async function callback(q,env){
 const id=q.id,chat=q.message?.chat?.id,mid=q.message?.message_id,data=q.data||"";
 if(!await owner(q,env)){await tg(env,"answerCallbackQuery",{callback_query_id:id,text:"دسترسی مجاز نیست.",show_alert:true});return;}
 await tg(env,"answerCallbackQuery",{callback_query_id:id});
 if(data.startsWith("nav:")){const k=data.slice(4);if(k==="main"){await panel(env,chat,mid);return;}await showMenu(env,chat,mid,k);return;}
 if(data.startsWith("ai:")){const p=data.slice(3);await setSetting(env,chat,"ai_provider",p);await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"ارائه‌دهنده پیش‌فرض روی "+p+" تنظیم شد.\nبرای گفتگو دستور /ai متن پرسش را بفرست. کلید API باید در Secret محیط Worker تعریف شده باشد.",reply_markup:back("ai")});return;}
 if(data.startsWith("msg:")){const action=data.slice(4);if(action==="auto"||action==="away"){const val=await toggle(env,chat,action==="auto"?"auto_reply":"away_mode");await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:(action==="auto"?"پاسخ‌گوی خودکار":"حالت منشی")+" "+(val==="1"?"فعال شد.":"غیرفعال شد.")+"\nقانون‌ها: /rule کلمه = پاسخ و /rules",reply_markup:back("messaging")});return;}if(action==="rules"||action==="clear"){if(action==="clear")await env.DB.prepare("DELETE FROM selfix_keyword_rules WHERE chat_id=?").bind(String(chat)).run();await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:action==="clear"?"همه قوانین پاسخ‌گویی پاک شدند.":"برای افزودن قانون در چت بنویس:\n/rule کلمه = پاسخ\nبرای دیدن قوانین: /rules",reply_markup:back("messaging")});return;}}
 if(data.startsWith("sec:")){const a=data.slice(4),map={links:"anti_links",spam:"anti_spam",words:"word_filter",quiet:"quiet_mode"},k=map[a];if(k){const val=await toggle(env,"global",k);await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"تنظیم "+a+": "+(val==="1"?"فعال":"غیرفعال")+".\nاین گزینه برای گروه‌ها اعمال می‌شود و به دسترسی مدیریتی ربات نیاز دارد.",reply_markup:back("security")});return;}}
 if(data.startsWith("grp:")){const a=data.slice(4);if(a==="welcome"||a==="join"){const val=await toggle(env,"global","welcome");await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"خوش‌آمدگویی و پیام ورود/خروج: "+(val==="1"?"فعال":"غیرفعال")+".\nبرای اعمال، ربات باید عضو گروه باشد.",reply_markup:back("groups")});return;}if(a==="rules"){await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"قوانین گروه را با دستور /setrules متن در گفتگوی خصوصی ذخیره کن. (این قابلیت در مرحله بعد به گروه متصل می‌شود.)",reply_markup:back("groups")});return;}if(a==="report"){const row=await env.DB.prepare("SELECT COUNT(*) AS n FROM selfix_group_messages WHERE chat_id=?").bind(String(chat)).first();await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"گزارش پیام‌های ثبت‌شده: "+(row?.n||0),reply_markup:back("groups")});return;}}
 if(data.startsWith("tool:")){const a=data.slice(5);const text=a==="id"?"شناسه گفتگوی پنل: "+chat:a==="calc"?"ماشین‌حساب: /calc (12+5)*3":"Worker فعال است؛ پایگاه داده در دسترس است.";await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text,reply_markup:back("tools")});return;}
 if(data.startsWith("profile:")){const a=data.slice(8);await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:a==="clock"?"زمان سرور: "+new Date().toISOString()+"\nزمان محلی را در دستگاه خودت ببین.":a==="bio"?"این بخش برای توضیحات نمایشی پنل است؛ Bot API اجازه تغییر بیوی حساب شخصی را نمی‌دهد.":"ظاهر دکمه‌ها توسط برنامه تلگرام تعیین می‌شود و Bot API رنگ دلخواه دکمه را پشتیبانی نمی‌کند.",reply_markup:back("profile")});return;}
 if(data==="vtr:about"){await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"SELFIX Bot • نسخه Cloudflare Worker\nپنل مدیریت و ابزارهای بات‌محور.",reply_markup:back("vtr")});return;}
}
export default {async fetch(request,env){
 const u=new URL(request.url);if(request.method==="GET"&&u.pathname==="/health")return json({service:"SELFIX Telegram Worker",status:"ok"});
 if(request.method!=="POST"||u.pathname!=="/telegram/webhook")return json({error:"not_found"},404);
 if(!sameSecret(request.headers.get("X-Telegram-Bot-Api-Secret-Token")||"",env.TELEGRAM_WEBHOOK_SECRET))return json({error:"unauthorized"},401);
 if(!env.BOT_TOKEN||!env.OWNER_ID||!env.DB)return json({error:"worker_not_configured"},503);
 let update;try{const raw=await request.text();if(raw.length>256000)return json({error:"payload_too_large"},413);update=JSON.parse(raw);}catch{return json({error:"invalid_json"},400);}
 try{
  if(Number.isInteger(update.update_id)){const old=await env.DB.prepare("SELECT update_id FROM selfix_bot_updates WHERE update_id=? LIMIT 1").bind(update.update_id).first();if(old)return json({ok:true,duplicate:true});}
  if(update.callback_query)await callback(update.callback_query,env);
  else if(update.message){if(update.message.chat?.type==="private")await handlePrivate(update.message,env);else await handleGroup(update.message,env);}
  if(Number.isInteger(update.update_id))await env.DB.prepare("INSERT OR IGNORE INTO selfix_bot_updates(update_id,processed_at) VALUES(?,?)").bind(update.update_id,new Date().toISOString()).run();
  return json({ok:true});
 }catch{return json({error:"processing_failed"},500);}
}};
