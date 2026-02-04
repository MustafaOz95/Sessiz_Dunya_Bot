# Telegram kullanıcı ihlalleri yönetimi
"""
Bu modül kullanıcı ihlallerini yönetir.

Kurallar:
- 1. ihlal → özel mesaj ile uyarı
- 2. ihlal → 10 dakika susturma
- 3. ihlal → gruptan ban

Özellikler:
- Telegram admin yetkisi kontrolü
- Yetkisiz işlem yapılmasın
- Süreli cezalar desteklensin
- Tüm işlemler loglansın

Fonksiyonlar:
- warn_user()
- mute_user()
- ban_user()
"""

from telegram import ChatPermissions, User, Chat
from telegram.ext import ContextTypes

import logging
from datetime import timedelta
from collections import defaultdict

# Basit log fonksiyonu
def log_action(action: str, user_id: int, chat_id: int):
    logging.info(f"{action} - user:{user_id} chat:{chat_id}")

async def is_admin(context: ContextTypes.DEFAULT_TYPE, chat: Chat, user_id: int) -> bool:
    member = await context.bot.get_chat_member(chat.id, user_id)
    return member.status in ["administrator", "creator"]

async def warn_user(context: ContextTypes.DEFAULT_TYPE, chat: Chat, user: User):
    # 1. ihlal: özel mesaj ile uyarı
    try:
        await context.bot.send_message(user.id, "Uyarı: Grubumuzda uygunsuz içerik paylaşmak yasaktır. Lütfen kurallara uyunuz.")
        log_action("warn", user.id, chat.id)
    except Exception as e:
        logging.error(f"Warn user error: {e}")

async def mute_user(context: ContextTypes.DEFAULT_TYPE, chat: Chat, user: User, duration_min: int = 10):
    # 2. ihlal: 10 dakika susturma
    try:
        if not await is_admin(context, chat, context.bot.id):
            logging.warning("Botun admin yetkisi yok, mute işlemi yapılamaz.")
            return
        until_date = context.bot.get_current_time() + timedelta(minutes=duration_min)
        permissions = ChatPermissions(can_send_messages=False)
        await context.bot.restrict_chat_member(chat.id, user.id, permissions=permissions, until_date=until_date)
        await context.bot.send_message(user.id, f"2. ihlal: {duration_min} dakika boyunca susturuldunuz.")
        log_action("mute", user.id, chat.id)
    except Exception as e:
        logging.error(f"Mute user error: {e}")

async def ban_user(context: ContextTypes.DEFAULT_TYPE, chat: Chat, user: User):
    # 3. ihlal: gruptan ban
    try:
        if not await is_admin(context, chat, context.bot.id):
            logging.warning("Botun admin yetkisi yok, ban işlemi yapılamaz.")
            return
        await context.bot.ban_chat_member(chat.id, user.id)
        await context.bot.send_message(user.id, "3. ihlal: Grubumuzdan kalıcı olarak banlandınız.")
        log_action("ban", user.id, chat.id)
    except Exception as e:
        logging.error(f"Ban user error: {e}")

user_warnings = defaultdict(int)
MAX_WARNING = 2

async def handle_violation(update, context):
    user_id = update.message.from_user.id
    chat_id = update.message.chat_id

    user_warnings[user_id] += 1

    if user_warnings[user_id] <= MAX_WARNING:
        await context.bot.send_message(
            chat_id=chat_id,
            text="⚠️ Sesli mesajında uygunsuz içerik tespit edildi. Lütfen dikkat et."
        )
    else:
        await context.bot.ban_chat_member(chat_id, user_id)
        await context.bot.send_message(
            chat_id=chat_id,
            text="⛔ Kurallara uymadığın için banlandın."
        )