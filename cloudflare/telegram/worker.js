const JSON_HEADERS = {"content-type":"application/json; charset=utf-8","cache-control":"no-store","x-content-type-options":"nosniff"};
function json(data,status=200){return new Response(JSON.stringify(data),{status,headers:JSON_HEADERS});}
function sameSecret(a,b){if(!a||!b||a.length!==b.length)return false;let d=0;for(let i=0;i<a.length;i++)d|=a.charCodeAt(i)^b.charCodeAt(i);return d===0;}
async function tg(env,method,payload){const r=await fetch("https://api.telegram.org/bot"+env.BOT_TOKEN+"/"+method,{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify(payload)});const j=await r.json().catch(()=>null);if(!r.ok||!j?.ok)throw new Error("Telegram API failed: "+method);return j.result;}
const b=(text,data,style="primary")=>({text,callback_data:data,style});
const kb=(rows)=>({inline_keyboard:rows});
const back=(to="main")=>kb([[b("↩️ بازگشت","nav:"+to,"danger")]]);
const main=()=>kb([[b("👤 پروفایل ربات","nav:profile"),b("💬 پیام‌رسانی","nav:messaging")],[b("🛡 امنیت گروه","nav:security"),b("👥 مدیریت گروه‌ها","nav:groups")],[b("📥 رسانه و فایل","nav:media"),b("🧰 جعبه ابزار","nav:tools")],[b("🤖 هوش مصنوعی","nav:ai")],[b("☁️ مدیریت Cloudflare","nav:cloudflare")],[b("ℹ️ راهنما و وضعیت","nav:help")]]);
const menus={
 profile:{title:"👤 پروفایل ربات",rows:[[b("🆔 اطلاعات واقعی ربات","profile:info"),b("🕒 زمان سرور","profile:clock")],[b("↩️ بازگشت","nav:main")]],body:"این بخش اطلاعات Bot API را نمایش می‌دهد. تغییر نام، بیو و عکس حساب شخصی فقط از مسیر سلف‌اکانت ممکن است."},
 messaging:{title:"💬 پیام‌رسانی",rows:[[b("🤖 پاسخ خودکار","msg:auto"),b("🕒 منشی / حالت غیبت","msg:away")],[b("🔑 راهنمای پاسخ کلمه‌ای","msg:rules"),b("🧹 پاک‌سازی قوانین","msg:clear")],[b("↩️ بازگشت","nav:main")]],body:"قوانین پاسخ‌گویی با /rule کلمه = پاسخ ساخته می‌شوند. مدیریت پیام‌های خصوصی دیگران فقط در گفتگوهایی ممکن است که پیام به ربات برسد."},
 security:{title:"🛡 امنیت گروه",rows:[[b("🔗 ضدلینک سراسری","sec:links"),b("⏱ ضداسپم سراسری","sec:spam")],[b("🔤 فیلتر واژه سراسری","sec:words")],[b("↩️ بازگشت","nav:main")]],body:"قفل‌ها و فیلترها فقط در گروه‌هایی اجرا می‌شوند که ربات عضو آن‌هاست و مجوز حذف پیام دارد. فرمان‌ها: /lock نوع و /unlock نوع."},
 groups:{title:"👥 مدیریت گروه‌ها",rows:[[b("🗂 فهرست گروه‌های ثبت‌شده","grp:list")],[b("👋 خوش‌آمدگویی","grp:welcome"),b("📋 راهنمای قوانین","grp:rules")],[b("📊 گزارش گروه‌ها","grp:report")],[b("↩️ بازگشت","nav:main")]],body:"فرمان‌ها در گروه: /antispam on|off، /filter add|del|list|on|off|clear، /welcome on|off، /forcejoin @channel|off، /setrules متن، /rules، /tagadmins، /report، /id. تنظیمات هر گروه جدا ذخیره می‌شود."},
 media:{title:"📥 رسانه و فایل",rows:[[b("📄 راهنمای مشخصات فایل","media:file")],[b("↩️ بازگشت","nav:main")]],body:"فایل یا رسانه را در گفتگوی خصوصی ربات ارسال کن تا نوع، اندازه و مشخصات قابل‌دسترسی نمایش داده شود. این Worker فایل را دانلود یا تبدیل نمی‌کند."},
 tools:{title:"🧰 جعبه ابزار",rows:[[b("🧮 ماشین‌حساب","tool:calc"),b("🔎 شناسه گفتگو","tool:id")],[b("📶 وضعیت واقعی سرویس","tool:status")],[b("📚 جستجوی ویکی‌پدیا","tool:wiki"),b("💱 نرخ ارز مرجع","tool:fx")],[b("₿ قیمت رمزارز","tool:crypto")],[b("↩️ بازگشت","nav:main")]],body:"برای شروع هر ابزار، دکمه آن را بزن و ورودی را در پیام بعدی بفرست. نرخ‌ها فقط از API منبع اعلام‌شده خوانده می‌شوند."},
 ai:{title:"🤖 هوش مصنوعی",rows:[[b("✨ Gemini","ai:gemini"),b("🤖 ChatGPT","ai:openai")],[b("🧠 DeepSeek","ai:deepseek")],[b("💻 متخصص برنامه‌نویسی","ai:role:programming")],[b("✍️ متخصص نویسندگی","ai:role:writing"),b("🌐 متخصص ترجمه","ai:role:translation")],[b("📚 متخصص آموزشی","ai:role:study"),b("🧩 متخصص عمومی","ai:role:general")],[b("↩️ بازگشت","nav:main")]],body:"برای پاسخ واقعی، کلید سرویس‌دهنده باید به‌صورت Secret در Worker تعریف شده باشد. سپس /ai متن پرسش را بفرست. کلید را در تلگرام ارسال نکن."},
 cloudflare:{title:"☁️ مدیریت Cloudflare",rows:[[b("📡 وضعیت Workerها","cf:workers")],[b("🗄 فهرست دیتابیس‌ها","cf:databases")],[b("🧪 سلامت اتصال D1","cf:health")],[b("↩️ بازگشت","nav:main")]],body:"پنل مدیریتی Cloudflare از API واقعی حساب می‌خواند. عملیات تغییر یا حذف منابع در این نسخه فعال نیست."},
 help:{title:"ℹ️ راهنما و وضعیت",rows:[[b("📶 بررسی اتصال و پایگاه داده","tool:status")],[b("↩️ بازگشت","nav:main")]],body:"فرمان‌ها: /start، /panel، /help، /id، /ping، /calc، /ai، /rule، /rules، /ruledelete، /ruleclear و .خاموشی. روشن‌سازی پس از خاموشی فقط با /start مالک در گفتگوی خصوصی انجام می‌شود."}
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
 const role=await setting(env,"global","ai_role","general");
 const instructions={programming:"نقش تو متخصص برنامه‌نویسی است. پاسخ فنی، دقیق و مرحله‌ای بده و کد امن و قابل‌آزمایش ارائه کن.",writing:"نقش تو ویراستار و نویسنده است. متن روشن، منسجم و متناسب با هدف کاربر تولید کن.",translation:"نقش تو مترجم حرفه‌ای است. معنی و لحن متن را حفظ کن و از توضیح اضافه خودداری کن.",study:"نقش تو آموزگار است. مفاهیم را ساده، مرحله‌ای و با مثال آموزشی توضیح بده.",general:"به‌عنوان دستیار عمومی، دقیق و بی‌طرف پاسخ بده."};
 const input="دستور نقش: "+(instructions[role]||instructions.general)+"\n\nدرخواست کاربر: "+prompt.slice(0,5500);
 let response;
 if(provider==="gemini"){response=await fetch(config.url+encodeURIComponent(config.key),{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({contents:[{parts:[{text:input}]}]})});const j=await response.json();if(!response.ok)throw new Error("AI provider error");return j.candidates?.[0]?.content?.parts?.map(x=>x.text||"").join("\n")||"پاسخی دریافت نشد.";}
 response=await fetch(config.url,{method:"POST",headers:{"content-type":"application/json","authorization":"Bearer "+config.key},body:JSON.stringify({model:provider==="deepseek"?"deepseek-chat":"gpt-4o-mini",messages:[{role:"user",content:input}],max_tokens:900})});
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


const toolbox={
 instagram:["Instagram","https://www.instagram.com/"],youtube:["YouTube","https://www.youtube.com/"],pinterest:["Pinterest","https://www.pinterest.com/"],freepik:["Freepik","https://www.freepik.com/"],spotify:["Spotify","https://open.spotify.com/"],soundcloud:["SoundCloud","https://soundcloud.com/"],aparat:["آپارات","https://www.aparat.com/"],wiki:["ویکی‌پدیا","https://fa.wikipedia.org/"],digikala:["دیجی‌کالا","https://www.digikala.com/"],tipax:["تیپاکس","https://tipaxco.com/"],football:["فوتبال","https://www.espn.com/soccer/"],gold:["نرخ طلا","https://www.tgju.org/"],crypto:["ارز دیجیتال","https://www.coingecko.com/"],fx:["نرخ ارز","https://www.xe.com/"]
};
function toolSearchUrl(k,q){const s=encodeURIComponent(q);const m={youtube:"https://www.youtube.com/results?search_query="+s,aparat:"https://www.aparat.com/result/"+s,freepik:"https://www.freepik.com/search?format=search&query="+s,wiki:"https://fa.wikipedia.org/w/index.php?search="+s,digikala:"https://www.digikala.com/search/?q="+s,soundcloud:"https://soundcloud.com/search?q="+s,spotify:"https://open.spotify.com/search/"+s,pinterest:"https://www.pinterest.com/search/pins/?q="+s};return m[k]||toolbox[k]?.[1]||"https://www.google.com/search?q="+s;}
async function runToolInput(env,chat,k,q){
 const s=q.trim().slice(0,100);
 if(k==="wiki"){try{const u="https://fa.wikipedia.org/api/rest_v1/page/summary/"+encodeURIComponent(s.replace(/\s+/g,"_"));const r=await fetch(u);const j=await r.json();if(r.ok&&j.extract){await send(env,chat,(j.title||s)+"\n\n"+j.extract.slice(0,3000),{reply_markup:kb([[{text:"📖 بازکردن مقاله",url:j.content_urls?.desktop?.page||u}]])});return;}}catch{}await send(env,chat,"مقاله‌ای پیدا نشد یا سرویس پاسخ نداد.");return;}
 if(k==="crypto"){const id=s.toLowerCase().replace(/[^a-z0-9-]/g,"").slice(0,40);try{const r=await fetch("https://api.coingecko.com/api/v3/simple/price?ids="+encodeURIComponent(id)+"&vs_currencies=usd,eur",{cf:{cacheTtl:60}});const j=await r.json();if(j[id]){await send(env,chat,id+"\nUSD: "+j[id].usd+"\nEUR: "+j[id].eur);return;}}catch{}await send(env,chat,"قیمت زنده در دسترس نیست یا شناسه ارز معتبر نیست؛ نمونه: bitcoin.");return;}
 if(k==="fx"){const code=s.toUpperCase().replace(/[^A-Z]/g,"").slice(0,3);if(code.length!==3){await send(env,chat,"کد سه‌حرفی ارز را بفرست؛ مثل EUR یا USD.");return;}try{const r=await fetch("https://open.er-api.com/v6/latest/"+code,{cf:{cacheTtl:300}});const j=await r.json();if(j.result==="success"){await send(env,chat,"مبنای "+code+"\nUSD: "+j.rates.USD+"\nEUR: "+j.rates.EUR+"\nبه‌روزرسانی: "+j.time_last_update_utc);return;}}catch{}await send(env,chat,"دریافت نرخ ارز ممکن نشد.");return;}
 const url=toolSearchUrl(k,s);await send(env,chat,"برای مشاهده نتیجه، منبع اصلی را باز کن. این ابزار دانلود محتوای خصوصی یا محافظت‌شده را دور نمی‌زند.",{reply_markup:kb([[{text:"🔎 بازکردن "+(toolbox[k]?.[0]||"سرویس"),url}]])});
}
async function handlePrivate(m,env){
 const chat=m.chat.id,txt=(m.text||"").trim(),isOwner=String(m.from?.id||"")===String(env.OWNER_ID);
 if(!isOwner){if(m.chat.type==="private")await send(env,chat,"این ربات خصوصی و مخصوص مدیر تنظیم شده است.");return;}
 if(/^\/start(?:@[A-Za-z0-9_]+)?(?:\s+.*)?$/i.test(txt)){await setSetting(env,"global","runtime_enabled","1");await panel(env,chat);return;}
 if(txt===".خاموشی"){await setSetting(env,"global","runtime_enabled","0");await send(env,chat,"⛔️ ربات در حالت خاموشی قرار گرفت. برای روشن‌کردن، /start را در گفتگوی خصوصی ربات بفرست.");return;}
 if(await setting(env,"global","runtime_enabled","1")!=="1"){await send(env,chat,"⛔️ ربات خاموش است. برای راه‌اندازی مجدد /start را بفرست.");return;}
 if(/^\/panel\b|^پنل$/i.test(txt)){await panel(env,chat);return;}
 if(/^\/help\b/i.test(txt)){await send(env,chat,"دستورات: /start /panel /help /id /ping /calc /ai /rule /rules /ruledelete /ruleclear و .خاموشی");return;}
 if(/^\/id\b/i.test(txt)){await send(env,chat,"شناسه گفتگو: "+chat+"\nشناسه کاربر: "+m.from.id);return;}
 if(/^\/ping\b/i.test(txt)){const started=Date.now();try{await tg(env,"getMe",{});await send(env,chat,"زمان پاسخ Telegram API: "+(Date.now()-started)+" ms");}catch{await send(env,chat,"ارتباط با Telegram API برقرار نشد.");}return;}
 const media=m.photo?.[m.photo.length-1]||m.document||m.video||m.animation||m.audio||m.voice||m.video_note||m.sticker;
 if(media){const kind=m.photo?"عکس":m.document?"سند":m.video?"ویدیو":m.animation?"گیف":m.audio?"صوت":m.voice?"ویس":m.video_note?"ویدیو گرد":"استیکر";const size=Number(media.file_size||0);const details=["نوع: "+kind,size?"حجم: "+(size/1024/1024).toFixed(2)+" مگابایت":null,m.document?.file_name?"نام فایل: "+m.document.file_name:null,m.document?.mime_type?"نوع MIME: "+m.document.mime_type:null].filter(Boolean).join("\n");await send(env,chat,"📎 مشخصات رسانه\n"+details+"\n\nاین Worker فقط اطلاعاتی را که Telegram ارائه می‌کند نمایش می‌دهد؛ دانلود و تبدیل فایل در این بخش فعال نیست.");return;}
 const pendingTool=await setting(env,chat,"tool_mode","");
 if(pendingTool&&txt&&!txt.startsWith("/")){await setSetting(env,chat,"tool_mode","");if(pendingTool==="calc"){try{await send(env,chat,"نتیجه: "+calculateExpression(txt));}catch{await send(env,chat,"عبارت نامعتبر است. فقط عملیات پایه و پرانتز پشتیبانی می‌شود.");}return;}await runToolInput(env,chat,pendingTool,txt);return;}
 if(/^\/awaytext\s+/i.test(txt)){const away=txt.replace(/^\/awaytext\s+/i,"").trim().slice(0,500);if(!away){await send(env,chat,"متن پیام غیبت خالی است.");return;}await setSetting(env,"global","away_text",away);await send(env,chat,"متن منشی ذخیره شد.");return;}
 if(txt.startsWith("/ai ")){const row=await env.DB.prepare("SELECT value FROM selfix_settings WHERE chat_id=? AND key='ai_provider'").bind(String(chat)).first();const provider=row?.value||"gemini";try{await send(env,chat,await aiReply(env,provider,txt.slice(4)));}catch{await send(env,chat,"ارتباط با سرویس هوش مصنوعی ناموفق بود. تنظیمات کلید و سهمیه را بررسی کن.");}return;}
 const auto=await setting(env,"global","auto_reply");
 if(auto==="1"&&txt&&!txt.startsWith("/")){const rule=await env.DB.prepare("SELECT reply FROM selfix_keyword_rules WHERE chat_id=? AND keyword=? LIMIT 1").bind("global",txt.toLowerCase()).first();if(rule){await send(env,chat,rule.reply);return;}}
 if(txt.startsWith("/rule ")){const parts=txt.slice(6).split("=",2);if(parts.length===2&&parts[0].trim()&&parts[1].trim()){await env.DB.prepare("INSERT INTO selfix_keyword_rules(chat_id,keyword,reply,created_at) VALUES(?,?,?,?) ON CONFLICT(chat_id,keyword) DO UPDATE SET reply=excluded.reply").bind("global",parts[0].trim().toLowerCase(),parts[1].trim().slice(0,1500),new Date().toISOString()).run();await send(env,chat,"قانون پاسخ‌گویی ذخیره شد.");}else await send(env,chat,"قالب: /rule کلمه = پاسخ");return;}
 if(/^\/rules\b/.test(txt)){const rows=await env.DB.prepare("SELECT keyword FROM selfix_keyword_rules WHERE chat_id=? ORDER BY keyword LIMIT 50").bind("global").all();await send(env,chat,"قوانین ثبت‌شده:\n"+(rows.results||[]).map(x=>"• "+x.keyword).join("\n"));return;}
 if(/^\/ruledelete\s+/i.test(txt)){const word=txt.replace(/^\/ruledelete\s+/i,"").trim().toLowerCase();if(!word){await send(env,chat,"قالب: /ruledelete کلمه");return;}await env.DB.prepare("DELETE FROM selfix_keyword_rules WHERE chat_id=? AND keyword=?").bind("global",word).run();await send(env,chat,"قانون حذف شد.");return;}
 if(/^\/ruleclear\b/i.test(txt)){await env.DB.prepare("DELETE FROM selfix_keyword_rules WHERE chat_id=?").bind("global").run();await send(env,chat,"تمام قوانین پاسخ‌گویی پاک شدند.");return;}
 if(txt.startsWith("/calc ")){const expr=txt.slice(6);if(!/^[0-9+\-*/().%\s]+$/.test(expr)||expr.length>100){await send(env,chat,"عبارت ریاضی معتبر نیست.");return;}try{const result=calculateExpression(expr);await send(env,chat,"نتیجه: "+result);}catch{await send(env,chat,"محاسبه انجام نشد.");}return;}
}
async function isGroupAdmin(env,chat,user){try{const m=await tg(env,"getChatMember",{chat_id:chat,user_id:user});return m.status==="creator"||m.status==="administrator";}catch{return false;}}
async function groupCommand(m,env,chat,txt){
 const cmd=txt.split(/\s+/)[0].split("@")[0].toLowerCase(),arg=txt.slice(txt.indexOf(" ")<0?txt.length:txt.indexOf(" ")+1).trim();
 const admin=await isGroupAdmin(env,chat,m.from?.id);
 const adminCommands=["/lock","/unlock","/mute","/unmute","/ban","/unban","/filter","/antispam","/welcome","/forcejoin","/setrules","/tagadmins","/report"];
 if(adminCommands.includes(cmd)&&!admin){await send(env,chat,"این فرمان فقط برای مدیران گروه است.");return true;}
 if(cmd==="/id"){const u=m.reply_to_message?.from||m.from;await send(env,chat,"نام: "+(u.first_name||"—")+"\nشناسه: "+u.id+"\nنام کاربری: "+(u.username?"@"+u.username:"ندارد"));return true;}
 if(cmd==="/ping"){const t=Date.now();try{await tg(env,"getMe",{});await send(env,chat,"زمان پاسخ API: "+(Date.now()-t)+" ms");}catch{await send(env,chat,"ارتباط با API برقرار نشد.");}return true;}
 if(cmd==="/lock"||cmd==="/unlock"){const types=["links","username","photos","stickers","gifs","forwards","replies","videos","audio","documents","voice","video_notes"];const type=arg.toLowerCase();if(!types.includes(type)){await send(env,chat,"نوع معتبر: "+types.join("، "));return true;}await setSetting(env,String(chat),"lock_"+type,cmd==="/lock"?"1":"0");await send(env,chat,(cmd==="/lock"?"قفل فعال شد: ":"قفل برداشته شد: ")+type);return true;}
 if(cmd==="/filter"){const p=arg.split(/\s+/);const action=p.shift();const word=p.join(" ").trim().toLowerCase();let words=(await setting(env,String(chat),"blocked_words","")).split("\n").filter(Boolean);if(action==="add"&&word){if(!words.includes(word))words.push(word);await setSetting(env,String(chat),"blocked_words",words.slice(0,200).join("\n"));await setSetting(env,String(chat),"word_filter","1");await send(env,chat,"واژه به فهرست فیلتر اضافه شد و فیلتر فعال است.");}else if(action==="del"&&word){words=words.filter(x=>x!==word);await setSetting(env,String(chat),"blocked_words",words.join("\n"));await send(env,chat,"واژه حذف شد.");}else if(action==="clear"){await setSetting(env,String(chat),"blocked_words","");await setSetting(env,String(chat),"word_filter","0");await send(env,chat,"فهرست فیلتر پاک و غیرفعال شد.");}else if(action==="on"||action==="off"){await setSetting(env,String(chat),"word_filter",action==="on"?"1":"0");await send(env,chat,"فیلتر کلمات "+(action==="on"?"فعال":"غیرفعال")+" شد.");}else if(action==="list"){await send(env,chat,words.length?words.join("\n"):"فهرست خالی است.");}else await send(env,chat,"استفاده: /filter add واژه | /filter del واژه | /filter list | /filter on|off | /filter clear");return true;}
 if(cmd==="/antispam"||cmd==="/welcome"){if(!["on","off"].includes(arg)){await send(env,chat,"مقدار باید on یا off باشد.");return true;}await setSetting(env,String(chat),cmd==="/antispam"?"anti_spam":"welcome",arg==="on"?"1":"0");await send(env,chat,"تنظیم ذخیره شد.");return true;}
 if(cmd==="/forcejoin"){if(arg==="off"){await setSetting(env,String(chat),"forcejoin_channel","");await send(env,chat,"عضویت اجباری غیرفعال شد.");return true;}if(!/^@[A-Za-z0-9_]{5,}$/.test(arg)){await send(env,chat,"کانال عمومی را با @username وارد کن؛ برای خاموش‌کردن /forcejoin off");return true;}await setSetting(env,String(chat),"forcejoin_channel",arg);await send(env,chat,"کانال عضویت اجباری ثبت شد: "+arg+"\nربات باید در آن کانال مدیر باشد تا عضویت کاربران را بررسی کند.");return true;}
 if(cmd==="/setrules"){if(!arg){await send(env,chat,"متن قوانین را بعد از دستور بنویس.");return true;}await setSetting(env,String(chat),"group_rules",arg.slice(0,3500));await send(env,chat,"قوانین گروه ذخیره شد.");return true;}
 if(cmd==="/rules"){const rules=await setting(env,String(chat),"group_rules","");await send(env,chat,rules||"هنوز قانونی ثبت نشده است.");return true;}
 if(cmd==="/report"){const row=await env.DB.prepare("SELECT COUNT(*) AS n FROM selfix_group_messages WHERE chat_id=?").bind(String(chat)).first();const words=(await setting(env,String(chat),"blocked_words","")).split("\n").filter(Boolean).length;await send(env,chat,"گزارش گروه\nپیام‌های ثبت‌شده: "+(row?.n||0)+"\nواژه‌های فیلتر: "+words+"\nضداسپم: "+(await setting(env,String(chat),"anti_spam","0")==="1"?"روشن":"خاموش"));return true;}
 if(cmd==="/tagadmins"){try{const admins=await tg(env,"getChatAdministrators",{chat_id:chat});const names=admins.slice(0,30).map(x=>(x.user.first_name||"مدیر")+(x.user.username?" (@"+x.user.username+")":""));await send(env,chat,"مدیران گروه:\n"+names.join("\n"));}catch{await send(env,chat,"فهرست مدیران قابل دریافت نیست.");}return true;}
 if(["/mute","/unmute","/ban","/unban"].includes(cmd)){const target=m.reply_to_message?.from;if(!target){await send(env,chat,"برای این فرمان باید به پیام کاربر ریپلای کنی.");return true;}if(target.is_bot){await send(env,chat,"این عملیات برای حساب ربات اجرا نمی‌شود.");return true;}try{if(cmd==="/ban")await tg(env,"banChatMember",{chat_id:chat,user_id:target.id});else if(cmd==="/unban")await tg(env,"unbanChatMember",{chat_id:chat,user_id:target.id,only_if_banned:true});else if(cmd==="/mute")await tg(env,"restrictChatMember",{chat_id:chat,user_id:target.id,permissions:{can_send_messages:false,can_send_audios:false,can_send_documents:false,can_send_photos:false,can_send_videos:false,can_send_video_notes:false,can_send_voice_notes:false,can_send_polls:false,can_send_other_messages:false,can_add_web_page_previews:false}});else await tg(env,"restrictChatMember",{chat_id:chat,user_id:target.id,permissions:{can_send_messages:true,can_send_audios:true,can_send_documents:true,can_send_photos:true,can_send_videos:true,can_send_video_notes:true,can_send_voice_notes:true,can_send_polls:true,can_send_other_messages:true,can_add_web_page_previews:true}});await send(env,chat,"عملیات انجام شد.");}catch{await send(env,chat,"عملیات ناموفق بود؛ مجوزهای مدیریتی ربات را بررسی کن.");}return true;}
 return false;
}
async function handleGroup(m,env){
 const chat=m.chat.id,txt=(m.text||m.caption||"").trim(),key=String(chat);
 if(txt===".خاموشی"&&String(m.from?.id||"")===String(env.OWNER_ID)){await setSetting(env,"global","runtime_enabled","0");await send(env,chat,"⛔️ ربات در حالت خاموشی قرار گرفت. برای روشن‌کردن، /start را در گفتگوی خصوصی ربات بفرست.");return;}
 if(await setting(env,"global","runtime_enabled","1")!=="1")return;
 try{await env.DB.prepare("INSERT INTO selfix_known_groups(chat_id,title,type,last_seen) VALUES(?,?,?,?) ON CONFLICT(chat_id) DO UPDATE SET title=excluded.title,type=excluded.type,last_seen=excluded.last_seen").bind(key,(m.chat.title||m.chat.username||"گروه بدون نام").slice(0,200),m.chat.type,new Date().toISOString()).run();}catch{}
 if(txt.startsWith("/")&&await groupCommand(m,env,chat,txt))return;
 const del=async()=>{try{await tg(env,"deleteMessage",{chat_id:chat,message_id:m.message_id});}catch{}};
 const locks={links:/(https?:\/\/|t\.me\/|telegram\.me\/)/i.test(txt),username:/@[a-zA-Z0-9_]{5,}/.test(txt),photos:!!m.photo,stickers:!!m.sticker,gifs:!!m.animation,forwards:!!m.forward_origin,replies:!!m.reply_to_message,videos:!!m.video,audio:!!m.audio,documents:!!m.document,voice:!!m.voice,video_notes:!!m.video_note};
 for(const [kind,hit] of Object.entries(locks)){const fallback=kind==="links"?await setting(env,"global","lock_links","0"):"0";if(hit&&await setting(env,key,"lock_"+kind,fallback)==="1"){await del();return;}}
 const filterOn=await setting(env,key,"word_filter","0");
 const words=(await setting(env,key,"blocked_words","")).split(/[\n,]/).map(x=>x.trim().toLowerCase()).filter(Boolean);
 if(filterOn==="1"&&words.some(w=>w&&txt.toLowerCase().includes(w))){await del();return;}
 const forceChannel=await setting(env,key,"forcejoin_channel","");
 if(forceChannel&&m.from?.id){try{const member=await tg(env,"getChatMember",{chat_id:forceChannel,user_id:m.from.id});if(["left","kicked"].includes(member.status)){await del();await send(env,chat,"برای ارسال پیام ابتدا در کانال "+forceChannel+" عضو شو.",{reply_markup:kb([[{text:"📌 عضویت در کانال",url:"https://t.me/"+forceChannel.slice(1)}]])});return;}}catch{ /* Fail open if membership cannot be verified. */ }}
 if(await setting(env,key,"anti_spam",await setting(env,"global","anti_spam"))==="1"&&txt.length>0){
  const now=Date.now(),uid=String(m.from?.id||0);
  const recent=await env.DB.prepare("SELECT COUNT(*) AS n FROM selfix_group_messages WHERE chat_id=? AND user_id=? AND created_at>=?").bind(key,uid,new Date(now-5000).toISOString()).first();
  await env.DB.prepare("INSERT INTO selfix_group_messages(chat_id,user_id,created_at) VALUES(?,?,?)").bind(key,uid,new Date(now).toISOString()).run();
  if((recent?.n||0)>=5){await del();return;}
 }
 if(m.from?.is_bot!==true&&txt&&!txt.startsWith("/")){
  if(await setting(env,"global","auto_reply","0")==="1"){
   const rule=await env.DB.prepare("SELECT reply FROM selfix_keyword_rules WHERE chat_id=? AND keyword=? LIMIT 1").bind("global",txt.toLowerCase()).first();
   if(rule?.reply){await send(env,chat,rule.reply);return;}
  }
  if(await setting(env,"global","away_mode","0")==="1"){
   const uid=String(m.from?.id||0),last=Number(await setting(env,key,"away_last_"+uid,"0"));
   if(Date.now()-last>60000){await setSetting(env,key,"away_last_"+uid,String(Date.now()));await send(env,chat,await setting(env,"global","away_text","در حال حاضر در دسترس نیستم؛ در اولین فرصت پاسخ می‌دهم."));}
  }
 }
 if(m.new_chat_members&&await setting(env,key,"welcome",await setting(env,"global","welcome"))==="1")await send(env,chat,"خوش آمدید "+m.new_chat_members.map(u=>u.first_name).join("، ")+" 🌱");
 if(m.left_chat_member&&await setting(env,key,"welcome",await setting(env,"global","welcome"))==="1")await send(env,chat,"یکی از اعضا گروه را ترک کرد.");
}
async function cloudflareApi(env,path){
 const base=(env.CLOUDFLARE_API_BASE||"https://api.cloudflare.com/client/v4").replace(/\/$/,"");
 if(!env.CLOUDFLARE_API_TOKEN||!env.CLOUDFLARE_ACCOUNT_ID)throw new Error("Cloudflare secrets are not configured");
 const response=await fetch(base+path,{headers:{authorization:"Bearer "+env.CLOUDFLARE_API_TOKEN,accept:"application/json"},signal:AbortSignal.timeout(10000)});
 const body=await response.json().catch(()=>null);
 if(!response.ok||!body?.success)throw new Error("Cloudflare API request failed");
 return body.result;
}
async function cloudflareWorkers(env){const result=await cloudflareApi(env,"/accounts/"+encodeURIComponent(env.CLOUDFLARE_ACCOUNT_ID)+"/workers/scripts");return Array.isArray(result)?result:[];}
async function cloudflareDatabases(env){const result=await cloudflareApi(env,"/accounts/"+encodeURIComponent(env.CLOUDFLARE_ACCOUNT_ID)+"/d1/database");return Array.isArray(result)?result:[];}
async function cloudflareWorkerInfo(env,id){const rows=await cloudflareWorkers(env);return rows.find(x=>String(x.id)===id)||null;}
async function cloudflareDatabaseInfo(env,id){const rows=await cloudflareDatabases(env);return rows.find(x=>String(x.uuid)===id)||null;}
async function callback(q,env){
 const id=q.id,chat=q.message?.chat?.id,mid=q.message?.message_id,data=q.data||"";
 if(!await owner(q,env)){await tg(env,"answerCallbackQuery",{callback_query_id:id,text:"دسترسی مجاز نیست.",show_alert:true});return;}
 if(await setting(env,"global","runtime_enabled","1")!=="1"){await tg(env,"answerCallbackQuery",{callback_query_id:id,text:"ربات خاموش است؛ برای روشن‌کردن /start را در گفتگوی خصوصی بفرست.",show_alert:true});return;}
 await tg(env,"answerCallbackQuery",{callback_query_id:id});
 if(data.startsWith("nav:")){const k=data.slice(4);if(k==="main"){await panel(env,chat,mid);return;}await showMenu(env,chat,mid,k);return;}
 if(data==="cf:workers"){
  try { const rows=await cloudflareWorkers(env); const buttons=rows.slice(0,20).map(w=>[b((w.id||"Worker")+" · "+String(w.modified_on||"").slice(0,10),"cf:worker:"+String(w.id))]); buttons.push([b("↩️ بازگشت","nav:cloudflare","danger")]); await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"📡 Workerهای واقعی حساب Cloudflare: "+rows.length+" مورد.",reply_markup:kb(buttons)}); }
  catch { await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"خواندن Workerها ناموفق بود. Secretهای Cloudflare را بررسی کن.",reply_markup:back("cloudflare")}); } return;
 }
 if(data==="cf:databases"){
  try { const rows=await cloudflareDatabases(env); const buttons=rows.slice(0,20).map(d=>[b((d.name||"D1")+" · "+(d.num_tables??"?")+" جدول","cf:db:"+d.uuid)]); buttons.push([b("↩️ بازگشت","nav:cloudflare","danger")]); await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"🗄 دیتابیس‌های D1 واقعی: "+rows.length+" مورد.",reply_markup:kb(buttons)}); }
  catch { await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"خواندن دیتابیس‌ها ناموفق بود. Secretهای Cloudflare را بررسی کن.",reply_markup:back("cloudflare")}); } return;
 }
 if(data==="cf:health"){
  let result=""; try{await env.DB.prepare("SELECT 1 AS ok").first();result="D1 متصل و پاسخ‌گو است.";}catch{result="اتصال D1 ناموفق است.";}
  await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"🧪 سلامت سرویس SELFIX
"+result+"
زمان UTC: "+new Date().toISOString(),reply_markup:back("cloudflare")});return;
 }
 if(data.startsWith("cf:worker:")){
  try{const id=data.slice(10);const row=await cloudflareWorkerInfo(env,id);await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:row?"Worker: "+row.id+"
آخرین تغییر: "+(row.modified_on||"نامشخص")+"
جزئیات نسخه در داشبورد Cloudflare قابل مدیریت است.":"Worker پیدا نشد.",reply_markup:back("cloudflare")});}
  catch{await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"جزئیات Worker دریافت نشد.",reply_markup:back("cloudflare")});}return;
 }
 if(data.startsWith("cf:db:")){
  try{const id=data.slice(6);const row=await cloudflareDatabaseInfo(env,id);await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:row?"D1 ID: "+id+"
تعداد جدول‌ها: "+(row.num_tables??"نامشخص")+"
حجم: "+(row.file_size??"نامشخص")+" بایت
محل: "+(row.jurisdiction||"پیش‌فرض"):"دیتابیس پیدا نشد.",reply_markup:back("cloudflare")});}
  catch{await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"جزئیات D1 دریافت نشد.",reply_markup:back("cloudflare")});}return;
 }
 if(data.startsWith("ai:role:")){const role=data.slice(8);if(!["programming","writing","translation","study","general"].includes(role))return;await setSetting(env,"global","ai_role",role);await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"نقش متخصص روی "+role+" تنظیم شد.\nاکنون /ai متن پرسش را بفرست.",reply_markup:back("ai")});return;}
 if(data.startsWith("ai:")){const p=data.slice(3);if(!["gemini","openai","deepseek"].includes(p))return;await setSetting(env,chat,"ai_provider",p);await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"ارائه‌دهنده پیش‌فرض روی "+p+" تنظیم شد.\nبرای گفتگو دستور /ai متن پرسش را بفرست. کلید API باید در Secret محیط Worker تعریف شده باشد.",reply_markup:back("ai")});return;}
 if(data.startsWith("msg:")){const action=data.slice(4);if(action==="auto"||action==="away"){const val=await toggle(env,"global",action==="auto"?"auto_reply":"away_mode");await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:(action==="auto"?"پاسخ‌گوی خودکار":"حالت منشی")+" "+(val==="1"?"فعال شد.":"غیرفعال شد.")+"\nقانون‌ها: /rule کلمه = پاسخ و /rules؛ متن غیبت: /awaytext متن",reply_markup:back("messaging")});return;}if(action==="rules"||action==="clear"){if(action==="clear")await env.DB.prepare("DELETE FROM selfix_keyword_rules WHERE chat_id=?").bind("global").run();await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:action==="clear"?"همه قوانین پاسخ‌گویی پاک شدند.":"برای افزودن قانون در چت بنویس:\n/rule کلمه = پاسخ\nبرای دیدن قوانین: /rules",reply_markup:back("messaging")});return;}}
 if(data.startsWith("sec:")){const a=data.slice(4),map={links:"lock_links",spam:"anti_spam",words:"word_filter"},k=map[a];if(k){const val=await toggle(env,"global",k);await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"تنظیم "+a+": "+(val==="1"?"فعال":"غیرفعال")+".\nاین گزینه برای گروه‌ها اعمال می‌شود و به دسترسی مدیریتی ربات نیاز دارد.",reply_markup:back("security")});return;}}
 if(data==="grp:list"){const rows=await env.DB.prepare("SELECT chat_id,title,type,last_seen FROM selfix_known_groups ORDER BY last_seen DESC LIMIT 20").all();const buttons=(rows.results||[]).map(x=>[b((x.title||"گروه")+" · "+x.type,"group:open:"+x.chat_id)]);buttons.push([b("↩️ بازگشت","nav:groups","danger")]);await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"گروه‌هایی که ربات در آن‌ها پیام دریافت کرده است:\nیک گروه را انتخاب کن. اگر گروهی دیده نمی‌شود، ربات را به گروه اضافه کن و یک پیام آزمایشی بفرست.",reply_markup:kb(buttons)});return;}
 if(data.startsWith("group:open:")){const gid=data.slice(11);if(!/^-?\d+$/.test(gid))return;const title=await env.DB.prepare("SELECT title FROM selfix_known_groups WHERE chat_id=?").bind(gid).first();if(!title){await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"گروه ثبت نشده است.",reply_markup:back("groups")});return;}const keys=["anti_spam","welcome","word_filter","lock_links","lock_username","lock_photos","lock_stickers","lock_gifs","lock_forwards","lock_replies","lock_videos","lock_audio","lock_voice","lock_documents","lock_video_notes"];const labels=["ضداسپم","خوش‌آمدگویی","فیلتر واژه","ضدلینک","قفل یوزرنیم","قفل عکس","قفل استیکر","قفل گیف","قفل فوروارد","قفل ریپلای","قفل ویدیو","قفل صوت","قفل ویس","قفل فایل","قفل ویدیو گرد"];const rows=[];for(let i=0;i<keys.length;i+=2){const pair=[];for(let j=i;j<Math.min(i+2,keys.length);j++){const v=await setting(env,gid,keys[j],"0");pair.push(b((v==="1"?"🟢 ":"⚪ ")+labels[j],"gset:"+gid+":"+keys[j],v==="1"?"success":"secondary"));}rows.push(pair);}rows.push([b("📋 نمایش قوانین","grules:"+gid)]);rows.push([b("↩️ فهرست گروه‌ها","grp:list","danger")]);await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"مدیریت گروه: "+title.title+"\nوضعیت‌ها با انتخاب هر دکمه تغییر می‌کنند. برای اجرا، ربات باید مجوز مدیریتی لازم را داشته باشد.",reply_markup:kb(rows)});return;}
 if(data.startsWith("gset:")){const parts=data.split(":");const gid=parts[1],key=parts[2];if(!/^-?\d+$/.test(gid)||!["anti_spam","welcome","word_filter","lock_links","lock_username","lock_photos","lock_stickers","lock_gifs","lock_forwards","lock_replies","lock_videos","lock_audio","lock_voice","lock_documents","lock_video_notes"].includes(key))return;const value=await toggle(env,gid,key);await tg(env,"answerCallbackQuery",{callback_query_id:id,text:value==="1"?"فعال شد":"غیرفعال شد"});const group=await env.DB.prepare("SELECT title FROM selfix_known_groups WHERE chat_id=?").bind(gid).first();const keys=["anti_spam","welcome","word_filter","lock_links","lock_username","lock_photos","lock_stickers","lock_gifs","lock_forwards","lock_replies","lock_videos","lock_audio","lock_voice","lock_documents","lock_video_notes"];const labels=["ضداسپم","خوش‌آمدگویی","فیلتر واژه","ضدلینک","قفل یوزرنیم","قفل عکس","قفل استیکر","قفل گیف","قفل فوروارد","قفل ریپلای","قفل ویدیو","قفل صوت","قفل ویس","قفل فایل","قفل ویدیو گرد"];const rows=[];for(let i=0;i<keys.length;i+=2){const pair=[];for(let j=i;j<Math.min(i+2,keys.length);j++){const v=await setting(env,gid,keys[j],"0");pair.push(b((v==="1"?"🟢 ":"⚪ ")+labels[j],"gset:"+gid+":"+keys[j],v==="1"?"success":"secondary"));}rows.push(pair);}rows.push([b("📋 نمایش قوانین","grules:"+gid)]);rows.push([b("↩️ فهرست گروه‌ها","grp:list","danger")]);await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"مدیریت گروه: "+(group?.title||gid)+"\nتنظیمات ذخیره شدند.",reply_markup:kb(rows)});return;}
 if(data.startsWith("grules:")){const gid=data.slice(7);const rules=await setting(env,gid,"group_rules","");await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"قوانین فعلی:\n"+(rules||"هنوز قانونی ثبت نشده است.")+"\n\nبرای تغییر قوانین، در خود گروه دستور /setrules متن قوانین را بفرست.",reply_markup:kb([[b("↩️ مدیریت گروه","group:open:"+gid)]])});return;}
 if(data.startsWith("grp:")){const a=data.slice(4);if(a==="welcome"||a==="join"){const val=await toggle(env,"global","welcome");await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"خوش‌آمدگویی و پیام ورود/خروج: "+(val==="1"?"فعال":"غیرفعال")+".\nبرای اعمال، ربات باید عضو گروه باشد.",reply_markup:back("groups")});return;}if(a==="rules"){await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"برای ذخیره قوانین، در خود گروه دستور زیر را بفرست:\n/setrules متن قوانین\nبرای نمایش قوانین همان گروه: /rules",reply_markup:back("groups")});return;}if(a==="report"){const row=await env.DB.prepare("SELECT COUNT(*) AS n FROM selfix_known_groups").first();const msgs=await env.DB.prepare("SELECT COUNT(*) AS n FROM selfix_group_messages").first();await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"گزارش کلی ربات\nگروه‌های ثبت‌شده: "+(row?.n||0)+"\nپیام‌های ثبت‌شده برای ضداسپم: "+(msgs?.n||0),reply_markup:back("groups")});return;}}
 if(data.startsWith("tool:")){
 const a=data.slice(5);
 const groups={downloads:{title:"📥 خدمات دانلود",rows:[[b("Instagram","tool:instagram"),b("YouTube","tool:youtube")],[b("Pinterest","tool:pinterest"),b("Freepik","tool:freepik")],[b("Spotify","tool:spotify"),b("SoundCloud","tool:soundcloud")]]},search:{title:"🔍 خدمات جستجو",rows:[[b("آپارات","tool:aparat"),b("Freepik","tool:freepik")],[b("ویکی‌پدیا","tool:wiki"),b("دیجی‌کالا","tool:digikala")],[b("YouTube","tool:youtube"),b("SoundCloud","tool:soundcloud")]]},info:{title:"ℹ️ خدمات اطلاعاتی",rows:[[b("پیگیری تیپاکس","tool:tipax"),b("داده‌های فوتبال","tool:football")],[b("نرخ طلا","tool:gold"),b("ارز دیجیتال","tool:crypto")],[b("نرخ ارز","tool:fx")]]}};
 if(groups[a]){await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:groups[a].title+"\nیک سرویس را انتخاب کن.",reply_markup:kb([...groups[a].rows,[b("↩️ جعبه ابزار","nav:tools","danger")]])});return;}
 if(toolbox[a]){await setSetting(env,chat,"tool_mode",a);const ask=a==="crypto"?"شناسه ارز را بفرست؛ مثل bitcoin.":a==="fx"?"کد سه‌حرفی ارز را بفرست؛ مثل EUR.":"عبارت یا موضوع موردنظر را بفرست.";await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:ask+"\n\nبرای سرویس‌های رسانه‌ای، فقط جستجو و دسترسی رسمی ارائه می‌شود؛ دانلود محتوای محافظت‌شده یا خصوصی پشتیبانی نمی‌شود.",reply_markup:back("tools")});return;}
 if(a==="id"){await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"شناسه گفتگو: "+chat+"\nشناسه مالک: "+(env.OWNER_ID||"—"),reply_markup:back("tools")});return;}
 if(a==="calc"){await setSetting(env,chat,"tool_mode","calc");await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"عبارت ریاضی را در پیام بعدی بفرست. نمونه: (12+5)*3\nعملیات پایه و پرانتز پشتیبانی می‌شوند.",reply_markup:back("tools")});return;}
 if(a==="status"){let bot="نامشخص";try{const me=await tg(env,"getMe",{});bot="@"+(me.username||"بدون نام کاربری");}catch{bot="اتصال ناموفق";}let db="ناموفق";try{await env.DB.prepare("SELECT 1").first();db="متصل";}catch{}await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"وضعیت واقعی سرویس\nربات تلگرام: "+bot+"\nپایگاه داده D1: "+db+"\nزمان UTC: "+new Date().toISOString(),reply_markup:back("tools")});return;}
 await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"عملیات ناشناخته است.",reply_markup:back("tools")});return;
}
 if(data==="media:file"){await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"برای مشاهده مشخصات، عکس، ویدیو، ویس یا سند را در پیام بعدی همین گفتگوی ربات ارسال کن. این Worker اطلاعاتی را که Telegram در آپدیت ارائه می‌کند نمایش می‌دهد و فایل را دانلود یا تبدیل نمی‌کند.",reply_markup:back("media")});return;}
 if(data.startsWith("profile:")){const a=data.slice(8);if(a==="info"){try{const me=await tg(env,"getMe",{});await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"اطلاعات ربات\nنام: "+(me.first_name||"—")+"\nشناسه: "+me.id+"\nنام کاربری: @"+(me.username||"—")+"\nقابلیت افزودن به گروه: "+(me.can_join_groups?"بله":"خیر"),reply_markup:back("profile")});}catch{await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"دریافت اطلاعات ربات ناموفق بود.",reply_markup:back("profile")});}return;}await tg(env,"editMessageText",{chat_id:chat,message_id:mid,text:"زمان UTC سرور: "+new Date().toISOString(),reply_markup:back("profile")});return;}
}
export default {async fetch(request,env){
 const u=new URL(request.url);if(request.method==="GET"&&u.pathname==="/health"){try{await env.DB.prepare("SELECT 1 AS ok").first();return json({service:"SELFIX Telegram Worker",status:"ok",database:"ok"});}catch{return json({service:"SELFIX Telegram Worker",status:"degraded",database:"unavailable"},503);}}
 if(request.method!=="POST"||u.pathname!=="/telegram/webhook")return json({error:"not_found"},404);
 if(!sameSecret(request.headers.get("X-Telegram-Bot-Api-Secret-Token")||"",env.TELEGRAM_WEBHOOK_SECRET))return json({error:"unauthorized"},401);
 if(!env.BOT_TOKEN||!env.OWNER_ID||!env.DB)return json({error:"worker_not_configured"},503);
 let update;try{const raw=await request.text();if(raw.length>256000)return json({error:"payload_too_large"},413);update=JSON.parse(raw);}catch{return json({error:"invalid_json"},400);}
 try{
  // Claim the update atomically before processing. This prevents concurrent
  // webhook retries from executing the same command twice.
  let claimed=false;
  if(Number.isInteger(update.update_id)){
   const claim=await env.DB.prepare("INSERT OR IGNORE INTO selfix_bot_updates(update_id,processed_at) VALUES(?,?)").bind(update.update_id,new Date().toISOString()).run();
   claimed=Number(claim.meta?.changes||0)>0;
   if(!claimed)return json({ok:true,duplicate:true});
  }
  try{
   if(update.callback_query)await callback(update.callback_query,env);
   else if(update.message){if(update.message.chat?.type==="private")await handlePrivate(update.message,env);else await handleGroup(update.message,env);}
   return json({ok:true});
  }catch(error){
   // Let Telegram retry after a transient failure; do not permanently mark
   // an update as processed when its handler did not finish.
   if(claimed)await env.DB.prepare("DELETE FROM selfix_bot_updates WHERE update_id=?").bind(update.update_id).run();
   throw error;
  }
 }catch{return json({error:"processing_failed"},500);}
}};
