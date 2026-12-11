"""Validated live gold and optional Iran-market rates; never invent prices."""
import logging, os, time
from dataclasses import dataclass, field
from datetime import datetime, timezone

logger=logging.getLogger(__name__)
DEFAULT_GOLD_URL="https://api.gold-api.com/price/XAU"
_DIGITS=str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٬٫","01234567890123456789,.")

def extract_path(data,path):
    cur=data
    for part in (path or "").split("."):
        if not part: raise KeyError("empty path")
        cur=cur[int(part)] if isinstance(cur,list) else cur[part]
    return cur

def parse_number(value):
    if isinstance(value,bool): raise ValueError("not numeric")
    if isinstance(value,str): value=float(value.translate(_DIGITS).replace(",","").replace(" ","").strip())
    elif isinstance(value,(int,float)): value=float(value)
    else: raise ValueError("not numeric")
    if not (0<value<float("inf")): raise ValueError("not positive finite")
    return value

@dataclass
class RatesConfig:
    gold_url:str=DEFAULT_GOLD_URL
    gold_path:str="price"
    iran_url:str=""
    usd_path:str=""
    gold18_path:str=""
    iran_unit:str="toman"
    cache_seconds:int=60
    @classmethod
    def from_env(cls):
        def e(k,d=""): return (os.getenv(k) or d).strip()
        try: cache=int(e("RATES_CACHE_SECONDS","60"))
        except ValueError: cache=60
        return cls(e("GOLD_OUNCE_API_URL",DEFAULT_GOLD_URL),e("GOLD_OUNCE_JSON_PATH","price"),
          e("IRAN_RATES_API_URL"),e("IRAN_USD_JSON_PATH"),e("IRAN_GOLD18_JSON_PATH"),
          "rial" if e("IRAN_RATES_UNIT","toman").lower()=="rial" else "toman",max(15,min(cache,600)))
    @property
    def iran_configured(self):
        return self.iran_url.startswith("https://") and bool(self.usd_path or self.gold18_path)

@dataclass
class RatesSnapshot:
    usd_toman:float=None
    gold18_toman:float=None
    ounce_usd:float=None
    fetched_at:object=None
    notes:list=field(default_factory=list)
    @property
    def has_any(self): return any(v is not None for v in (self.usd_toman,self.gold18_toman,self.ounce_usd))

def build_snapshot(config,gold_json,iran_json,notes=None):
    s=RatesSnapshot(fetched_at=datetime.now(timezone.utc),notes=list(notes or []))
    if gold_json is not None:
        try: s.ounce_usd=parse_number(extract_path(gold_json,config.gold_path))
        except (KeyError,IndexError,ValueError,TypeError): s.notes.append("قیمت انس جهانی از پاسخ سرویس قابل‌خواندن نبود.")
    if iran_json is not None:
        for attr,path,label in (("usd_toman",config.usd_path,"دلار"),("gold18_toman",config.gold18_path,"طلای ۱۸ عیار")):
            if path:
                try:
                    v=parse_number(extract_path(iran_json,path))
                    setattr(s,attr,v/10 if config.iran_unit=="rial" else v)
                except (KeyError,IndexError,ValueError,TypeError): s.notes.append(f"قیمت {label} از پاسخ سرویس قابل‌خواندن نبود.")
    return s

def format_snapshot(s,config):
    fmt=lambda v,d=0: f"{v:,.{d}f}"
    lines=["💵 نرخ ارز و طلا","",
      "• دلار: "+(fmt(s.usd_toman)+" تومان" if s.usd_toman else "در دسترس نیست"),
      "• طلای ۱۸ عیار (هر گرم): "+(fmt(s.gold18_toman)+" تومان" if s.gold18_toman else "در دسترس نیست"),
      "• انس جهانی طلا: "+(fmt(s.ounce_usd,2)+" دلار" if s.ounce_usd else "در دسترس نیست")]
    if not config.iran_configured: lines += ["","منبع زنده و معتبر بازار ایران پیکربندی نشده؛ عددی برای دلار و طلای ۱۸ عیار نمایش داده نمی‌شود."]
    lines += ["⚠️ "+n for n in s.notes[:3]]
    if s.fetched_at and s.has_any: lines += ["","آخرین دریافت: "+s.fetched_at.strftime("%Y-%m-%d %H:%M:%S UTC")]
    return "\n".join(lines)

_cache={"at":0.0,"snapshot":None}
async def _json(session,url):
    async with session.get(url) as r:
        if r.status!=200: raise RuntimeError(f"HTTP {r.status}")
        return await r.json(content_type=None)

async def get_rates(config=None,force=False):
    import aiohttp
    config=config or RatesConfig.from_env(); now=time.monotonic()
    if not force and _cache["snapshot"] is not None and now-_cache["at"]<config.cache_seconds: return _cache["snapshot"]
    timeout=aiohttp.ClientTimeout(total=12,connect=5); gold=iran=None; notes=[]
    async with aiohttp.ClientSession(timeout=timeout) as session:
        if config.gold_url.startswith("https://"):
            try: gold=await _json(session,config.gold_url)
            except Exception as exc: logger.warning("Gold rates unavailable: %s",type(exc).__name__); notes.append("دریافت انس جهانی ناموفق بود.")
        if config.iran_configured:
            try: iran=await _json(session,config.iran_url)
            except Exception as exc: logger.warning("Iran rates unavailable: %s",type(exc).__name__); notes.append("دریافت نرخ بازار ایران ناموفق بود.")
    snapshot=build_snapshot(config,gold,iran,notes)
    if snapshot.has_any: _cache.update(at=now,snapshot=snapshot)
    return snapshot
