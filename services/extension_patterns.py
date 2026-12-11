"""Command patterns for optional SELFIX extensions."""
ANIMATION_PATTERN = r"^\.(?:انیمیشن|anim)(?:\s+(تایپ|کلمه|چشمک|type|word|blink))?\s+(.+)$"
SELF_DESTRUCT_PATTERN = r"^\.(?:خودحذف|selfdestruct)\s+((?:[0-9۰-۹]+[smhd])+|(?:[0-9۰-۹]+(?:ثانیه|دقیقه|ساعت|روز))+)\s+(.+)$"
MAX_SELF_DESTRUCT_SECONDS = 3600
