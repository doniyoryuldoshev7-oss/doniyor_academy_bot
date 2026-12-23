"""20 MB dan katta videoni Telegram'dan diskka olish (Bot API bermaydi, MTProto beradi).

Joylashuvi: app/services/katta_fayl.py

ALOHIDA jarayonda ishlaydi: python -m app.services.katta_fayl <xabar_id> <hajm> <fayl>
Telethon ~100 MB xotira oladi; jarayon tugashi bilan hammasi tizimga qaytadi, botda qolmaydi.
Kerak: TG_API_ID va TG_API_HASH (my.telegram.org, tekin). Sessiya saqlanmaydi.
"""
from __future__ import annotations

import asyncio
import os
import sys


async def main(msg_id: int, size: int, path: str) -> int:
    from telethon import TelegramClient
    from telethon.sessions import StringSession

    client = TelegramClient(StringSession(), int(os.environ["TG_API_ID"]), os.environ["TG_API_HASH"],
                            receive_updates=False, connection_retries=3)
    try:
        await client.start(bot_token=os.environ["BOT_TOKEN"])
        # Shaxsiy chatda xabar raqami akkaunt bo'yicha yagona: chat ko'rsatilmaydi
        msg = await client.get_messages(None, ids=msg_id)
        if not msg or not msg.file or msg.file.size != size:  # boshqa fayl chiqib ketmasin
            print("xabar topilmadi yoki undagi fayl boshqa", file=sys.stderr)
            return 3
        await client.download_media(msg, file=path)
        return 0
    finally:
        await client.disconnect()


if __name__ == "__main__":
    sys.exit(asyncio.run(main(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3])))
