"""Bounded edit-based text animation."""
import asyncio
import logging

logger = logging.getLogger(__name__)
MAX_TEXT, MAX_FRAMES, MIN_DELAY = 200, 30, 1.0
STYLES = {"تایپ":"type","کلمه":"word","چشمک":"blink","type":"type","word":"word","blink":"blink"}

def build_frames(text, style="type"):
    text=(text or "").strip()
    if not text: raise ValueError("متن انیمیشن خالی است.")
    if len(text)>MAX_TEXT: raise ValueError(f"متن انیمیشن حداکثر {MAX_TEXT} نویسه می‌تواند باشد.")
    style=STYLES.get(style,style)
    if style=="type":
        step=max(1,-(-len(text)//(MAX_FRAMES-1)))
        frames=[text[:i]+"▌" for i in range(step,len(text),step)]
    elif style=="word":
        words=text.split(); step=max(1,-(-len(words)//(MAX_FRAMES-1)))
        frames=[" ".join(words[:i]) for i in range(step,len(words),step)]
    elif style=="blink": frames=[text,"▫️"*min(len(text),12),text,"▫️"*min(len(text),12)]
    else: raise ValueError("سبک نامعتبر است: تایپ، کلمه یا چشمک")
    frames.append(text)
    result=[]
    for frame in frames:
        if not result or frame!=result[-1]: result.append(frame)
    return result

async def animate(event,text,style="type",delay=MIN_DELAY):
    frames=build_frames(text,style); delay=max(MIN_DELAY,float(delay)); edits=0
    for i,frame in enumerate(frames):
        try:
            await event.edit(frame,parse_mode=None); edits+=1
        except Exception as exc:
            name=type(exc).__name__
            if name=="MessageNotModifiedError": continue
            if name=="FloodWaitError":
                logger.warning("Animation stopped by Telegram flood wait"); break
            raise
        if i<len(frames)-1: await asyncio.sleep(delay)
    return edits
