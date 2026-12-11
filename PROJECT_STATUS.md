# VTR SelfBot - Project Status

## Branch: selfff

Complete Telegram SelfBot with glass-style panel (VTR / Self1sazbot style).

## Features Implemented

### Profile
- Live clock in name/bio
- Change name, bio, photo
- Copy profile

### Messaging
- Secretary (auto-reply when away)
- Keyword auto-reply
- Auto-seen
- Auto-react
- Fake actions (typing, voice, etc)
- Always online
- Text formatting

### Security
- Chat guard (deleted/edited messages)
- Locks (link, username, photo, reply, sticker, gif, forward, pv)
- Block/Unblock by reply
- Silence list
- Spy list

### Groups
- Tag admins
- Word filter

### Media
- Download from TikTok/Instagram URL
- Download by reply
- Convert to video note (round video)

### Toolbox
- User info
- Ping
- Calculator
- Translate
- Currency rates (USD, gold)
- Rigged dice games (dice, dart, basketball, football, bowling)

### Login
- Phone + code + 2FA only (no API from user)
- Like Telegram Web / Connected Devices

## How to run

```bash
pip install -r requirements.txt
cp .env.example .env
# fill API_ID, API_HASH, BOT_TOKEN, OWNER_ID
python run_helper.py
python run_selfbot.py
```

## Structure

```
config/
database/
services/   # profile, messaging, security, groups, media, tools
selfbot/    # Telethon client + all handlers
helper/     # glass panel bot + login
```

Full source is also available as zip from the build artifacts.
