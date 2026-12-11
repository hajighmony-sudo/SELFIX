#!/usr/bin/env python3
"""اجرای ربات هلپر"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database.db import init_db
from helper.bot import main

if __name__ == "__main__":
    asyncio.run(init_db())
    main()
