"""
Ceza sistemi modülü.
Kullanıcı ihlallerini yönetir: uyarı, susturma, ban.
"""

import logging
from datetime import datetime, timedelta
from typing import Optional
from telegram import Update, ChatPermissions
from telegram.ext import ContextTypes

from config.config import WARN_LIMIT, MUTE_DURATION_MINUTES, MUTE_LIMIT
from db.database import get_warning_count, get_mute_count, increment_mute_count, log_action

logger = logging.getLogger(__name__)

_missing_permission_notified = set()


async def is_user_admin(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int) -> bool:
    """Kullanıcının grup yöneticisi olup olmadığını kontrol eder."""
    member = await context.bot.get_chat_member(chat_id, user_id)
    return member.status in {"administrator", "creator"}


async def bot_has_restrict_permissions(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> bool:
    """Botun kısıtlama/ban yetkisi var mı kontrol eder."""
    try:
        member = await context.bot.get_chat_member(chat_id, context.bot.id)
    except Exception as exc:  # pragma: no cover - ağ/izin hataları
        logger.warning(f"⚠️ Bot yetki kontrolü başarısız | chat_id={chat_id} | error={exc}")
        return False

    if member.status == "creator":
        return True

    if member.status == "administrator":
        return bool(getattr(member, "can_restrict_members", False))

    return False


async def punish_user(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    words: list,
    warning_count: Optional[int] = None,
):
    """
    Kullanıcıya uyarı verir, limit aşılırsa kısıtlama (mute) uygular.

    Args:
        update: Telegram update objesi
        context: Telegram context objesi
        words: Tespit edilen yasaklı kelimeler
        warning_count: Güncel uyarı sayısı (boşsa DB'den okunur)
    """
    if not update.message:
        return

    user = update.message.from_user
    chat_id = update.message.chat_id
    user_id = user.id
    username = user.username or user.first_name or str(user_id)

    if await is_user_admin(context, chat_id, user_id):
        logger.info(f"ℹ️ Yönetici tespit edildi, ceza uygulanmadı | user_id={user_id}")
        return

    # Veritabanından uyarı sayısını al
    warning_count = warning_count if warning_count is not None else get_warning_count(user_id)
    words_str = ", ".join(words) if words else "bilinmiyor"

    logger.info(
        f"⚠️ Ceza işlemi | user_id={user_id} | warnings={warning_count} | words={words_str}"
    )

    if warning_count >= WARN_LIMIT:
        # Susturma uygula (ban yerine)
        can_enforce = await bot_has_restrict_permissions(context, chat_id)
        if not can_enforce:
            if chat_id not in _missing_permission_notified:
                await context.bot.send_message(
                    chat_id=chat_id,
                    text=(
                        "⚠️ Banlama modu pasif: Botun 'Üyeleri kısıtlama/ban' yetkisi yok. "
                        "Lütfen bota yönetici yetkisi verin."
                    ),
                )
                _missing_permission_notified.add(chat_id)

            log_action(user_id, "mute_skipped", f"Yetki yok | words={words_str}")
            logger.warning(
                f"🚫 Susturma uygulanamadı (yetki yok) | chat_id={chat_id} | user_id={user_id}"
            )
            return

        reason = f"Yasaklı kelimeler: {words_str}"
        await mute_user(update, context, duration_min=MUTE_DURATION_MINUTES, reason=reason)
    else:
        # Uyarı ver
        try:
            log_action(user_id, "warn", f"Yasaklı kelimeler: {words_str}")

            await update.message.reply_text(
                f"⚠️ Uyarı {warning_count}/{WARN_LIMIT}\n"
                f"👤 Kullanıcı: {username}\n"
                f"📋 Yasaklı kelimeler: {words_str}\n"
                f"❗ {WARN_LIMIT}. uyarıdan sonra otomatik susturulacaksınız."
            )
            logger.info(f"⚠️ Uyarı verildi | user_id={user_id} | count={warning_count}")

        except Exception as e:  # pragma: no cover - Telegram API hataları
            logger.error(f"❌ Uyarı hatası | user_id={user_id} | error={e}")


async def mute_user(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    duration_min: int = MUTE_DURATION_MINUTES,
    reason: Optional[str] = None,
):
    """
    Kullanıcıyı belirli süre susturur.
    3 kez susturulursa otomatik olarak gruptan atılır (ban).
    """
    if not update.message:
        return

    user = update.message.from_user
    chat_id = update.message.chat_id
    username = user.username or user.first_name or str(user.id)

    # Mute sayısını artır
    mute_count = increment_mute_count(user.id, username)
    
    logger.info(
        f"🔇 Susturma sayısı | user_id={user.id} | mute_count={mute_count}/{MUTE_LIMIT}"
    )

    # 3 mute'a ulaştıysa ban uygula
    if mute_count >= MUTE_LIMIT:
        await ban_user(update, context, reason=f"{MUTE_LIMIT} kez susturuldu. {reason or ''}")
        return

    try:
        permissions = ChatPermissions(
            can_send_messages=False,
            can_send_audios=False,
            can_send_documents=False,
            can_send_photos=False,
            can_send_videos=False,
            can_send_video_notes=False,
            can_send_voice_notes=False,
            can_send_polls=False,
            can_send_other_messages=False,
            can_add_web_page_previews=False,
        )
        until_date = datetime.utcnow() + timedelta(minutes=duration_min)

        await context.bot.restrict_chat_member(
            chat_id,
            user.id,
            permissions=permissions,
            until_date=until_date,
        )

        reason_text = reason or f"{duration_min} dakika susturuldu"
        log_action(user.id, "mute", reason_text)

        remaining_mutes = MUTE_LIMIT - mute_count
        await update.message.reply_text(
            f"🔇 {user.first_name} {duration_min} dakika susturuldu.\n"
            f"⚠️ Susturma: {mute_count}/{MUTE_LIMIT}\n"
            f"❗ {remaining_mutes} susturma hakkı kaldı. Sonrasında gruptan atılacaksınız!"
            + (f"\n📋 Sebep: {reason}" if reason else "")
        )
        logger.info(
            f"🔇 Kullanıcı susturuldu | user_id={user.id} | duration={duration_min} | mute_count={mute_count}"
        )

    except Exception as e:  # pragma: no cover - Telegram API hataları
        error_msg = str(e).lower()
        logger.error(f"❌ Mute hatası | user_id={user.id} | error={e}")
        
        if "not enough rights" in error_msg or "admin" in error_msg or "yetkili" in error_msg:
            await update.message.reply_text(
                "❌ Susturma uygulanamadı!\n\n"
                "🤖 Botun 'Üyeleri kısıtlama' yetkisi yok.\n"
                "💡 Lütfen bota yönetici yetkisi verin."
            )


async def ban_user(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    reason: Optional[str] = None,
):
    """
    Kullanıcıyı gruptan yasaklar (ban).
    """
    if not update.message:
        return

    user = update.message.from_user
    chat_id = update.message.chat_id

    try:
        await context.bot.ban_chat_member(chat_id, user.id)

        reason_text = reason or "Kural ihlali"
        log_action(user.id, "ban", reason_text)

        await update.message.reply_text(
            f"🚫 {user.first_name} gruptan yasaklandı!\n"
            f"📋 Sebep: {reason_text}\n\n"
            f"ℹ️ Yasağın kaldırılması için grup yöneticileriyle iletişime geçin."
        )
        logger.info(
            f"🚫 Kullanıcı banlandı | user_id={user.id} | reason={reason_text}"
        )

    except Exception as e:  # pragma: no cover - Telegram API hataları
        error_msg = str(e).lower()
        logger.error(f"❌ Ban hatası | user_id={user.id} | error={e}")
        
        if "not enough rights" in error_msg or "admin" in error_msg or "yetkili" in error_msg:
            await update.message.reply_text(
                "❌ Banlama uygulanamadı!\n\n"
                "🤖 Botun 'Üyeleri kısıtlama' yetkisi yok.\n"
                "💡 Lütfen bota yönetici yetkisi verin."
            )
        elif "user is an administrator" in error_msg:
            await update.message.reply_text(
                "❌ Banlama uygulanamadı!\n\n"
                "👑 Bu kullanıcı bir yönetici.\n"
                "Yöneticiler banlanamaz."
            )


async def unmute_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Kullanıcının susturmasını kaldırır."""
    if not update.message:
        return

    user = update.message.from_user
    chat_id = update.message.chat_id

    try:
        permissions = ChatPermissions(
            can_send_messages=True,
            can_send_audios=True,
            can_send_documents=True,
            can_send_photos=True,
            can_send_videos=True,
            can_send_video_notes=True,
            can_send_voice_notes=True,
            can_send_polls=True,
            can_send_other_messages=True,
            can_add_web_page_previews=True,
        )

        await context.bot.restrict_chat_member(
            chat_id,
            user.id,
            permissions=permissions,
        )

        log_action(user.id, "unmute", "Susturma kaldırıldı")
        logger.info(f"🔊 Susturma kaldırıldı | user_id={user.id}")

    except Exception as e:  # pragma: no cover - Telegram API hataları
        error_msg = str(e).lower()
        logger.error(f"❌ Unmute hatası | user_id={user.id} | error={e}")
        
        if "not enough rights" in error_msg or "admin" in error_msg or "yetkili" in error_msg:
            await update.message.reply_text(
                "❌ Susturma kaldırılamadı!\n\n"
                "🤖 Botun 'Üyeleri kısıtlama' yetkisi yok.\n"
                "💡 Lütfen bota yönetici yetkisi verin."
            )
