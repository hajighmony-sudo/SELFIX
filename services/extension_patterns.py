"""Command patterns for optional SELFIX extensions."""
ANIMATION_PATTERN = r"^\.(?:انیمیشن|anim)(?:\s+(تایپ|کلمه|چشمک|type|word|blink))?\s+(.+)$"
SELF_DESTRUCT_PATTERN = r"^\.(?:خودحذف|selfdestruct)\s+((?:\d+[smhd])+)\s+(.+)$"
MAX_SELF_DESTRUCT_SECONDS = 3600
