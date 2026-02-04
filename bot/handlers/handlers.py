"""
Ana mesaj handler modülü.
Text, voice ve audio mesajlarını yakalar, işler ve gerekirse cezalandırır.
"""

import os
import tempfile
import logging
from datetime import datetime
from telegram import Update
from telegram.ext import ContextTypes

from speech.speech_to_text import speech_to_text
from moderation.analyzer import analyze_text
from bot.punishments import punish_user, is_user_admin
from logs.logger import log_event, log_violation, log_violation_json
from db.database import log_violation as db_log_violation, increment_warning

logger = logging.getLogger(__name__)

SUPPORTED_MIME_TYPES = {
    "audio/ogg": ".ogg",
    "audio/mpeg": ".mp3",
    "audio/mp4": ".mp4",
    "audio/x-wav": ".wav",
}

MAX_FILE_SIZE_MB = 20


def get_extension(file_obj) -> str:
    """Dosya uzantısını belirler."""
    return SUPPORTED_MIME_TYPES.get(
        getattr(file_obj, "mime_type", None),
        ".ogg"
    )


async def process_voice_message(update: Update, context: ContextTypes.DEFAULT_TYPE, file_path: str):
    """
    Ses dosyasını yazıya çevirir, analiz eder, gerekirse ceza uygular.
    """
    user = update.message.from_user
    user_id = user.id

    try:
        logger.info(f"🧠 Whisper ile ses çözümleniyor | user_id={user_id}")

        # Ses → Text
        text = speech_to_text(file_path)

        if not text or text.strip() == "":
            logger.warning(f"⚠️ Ses çözümlenemedi veya boş | user_id={user_id}")
            return

        logger.info(f"📝 Çözümlenen metin: {text[:100]}...")
        log_event(user_id, text, "voice_transcribed")

        # Metin analizi
        analysis = analyze_text(text)

        if analysis["has_violation"]:
            logger.warning(f"🚨 Sesli mesajda ihlal tespit edildi | user_id={user_id} | words={analysis['found_words']}")
            log_violation(user_id, text, analysis["found_words"])
            log_violation_json(
                user_id,
                user.username or user.first_name or str(user_id),
                update.message.chat_id,
                text,
                analysis["found_words"],
                source="voice",
            )
            db_log_violation(user_id, text, analysis["level"])

            if await is_user_admin(context, update.message.chat_id, user_id):
                logger.info(f"ℹ️ Yönetici ses ihlali, ceza uygulanmadı | user_id={user_id}")
                return

            warning_count = increment_warning(user_id, user.username)
            await punish_user(update, context, analysis["found_words"], warning_count=warning_count)
        else:
            logger.info(f"✅ Sesli mesaj temiz | user_id={user_id}")

    except Exception as e:
        logger.exception(f"❌ Ses analiz hatası | user_id={user_id} | error={e}")

    finally:
        # Geçici dosyayı temizle
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
                logger.info(f"🧹 Geçici dosya silindi: {file_path}")
            except Exception as e:
                logger.warning(f"⚠️ Dosya silinemedi: {e}")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Tüm mesajları yakalar: text, voice, audio.
    - Text mesajları analiz eder
    - Ses mesajlarını indirir ve işler
    - Tüm işlemleri loglar
    """
    if not update.message:
        return

    user = update.message.from_user
    if not user:
        return

    user_id = user.id
    chat_id = update.message.chat_id
    username = user.username or user.first_name or str(user_id)

    # === TEXT MESAJI ===
    if update.message.text:
        text = update.message.text

        # /start gibi komutları atla
        if text.startswith("/"):
            return

        logger.info(f"📝 Text mesajı alındı | user_id={user_id} | text={text[:50]}")
        log_event(user_id, text, "text_received")

        analysis = analyze_text(text)

        if analysis["has_violation"]:
            logger.warning(f"🚨 Text ihlali tespit edildi | user_id={user_id} | words={analysis['found_words']}")
            log_violation(user_id, text, analysis["found_words"])
            log_violation_json(
                user_id,
                username,
                chat_id,
                text,
                analysis["found_words"],
                source="text",
            )
            db_log_violation(user_id, text, analysis["level"])

            if await is_user_admin(context, chat_id, user_id):
                logger.info(f"ℹ️ Yönetici text ihlali, ceza uygulanmadı | user_id={user_id}")
                return

            warning_count = increment_warning(user_id, username)
            await punish_user(update, context, analysis["found_words"], warning_count=warning_count)
        else:
            logger.info(f"✅ Text temiz | user_id={user_id}")

        return

    # === VOICE MESAJI ===
    if update.message.voice:
        file_obj = update.message.voice
        ext = ".ogg"
        logger.info(f"🎤 Voice mesajı alındı | user_id={user_id}")
        log_event(user_id, "voice_message", "voice_received")

    # === AUDIO MESAJI ===
    elif update.message.audio:
        file_obj = update.message.audio
        ext = get_extension(file_obj)
        logger.info(f"🎵 Audio mesajı alındı | user_id={user_id}")
        log_event(user_id, "audio_message", "audio_received")

    else:
        return

    # Dosya boyutu kontrolü
    if file_obj.file_size and file_obj.file_size > MAX_FILE_SIZE_MB * 1024 * 1024:
        logger.warning(f"⚠️ Dosya çok büyük | user_id={user_id} | size={file_obj.file_size}")
        await update.message.reply_text("⚠️ Dosya boyutu çok büyük (max 20MB)")
        return

    # Dosyayı indir
    try:
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filename = f"{user_id}_{timestamp}{ext}"
        file_path = os.path.join(tempfile.gettempdir(), filename)

        telegram_file = await context.bot.get_file(file_obj.file_id)
        await telegram_file.download_to_drive(file_path)

        logger.info(f"📥 Dosya indirildi | path={file_path}")

        # Ses işleme
        await process_voice_message(update, context, file_path)

    except Exception as e:
        logger.exception(f"❌ Ses dosyası işlenirken hata | user_id={user_id} | error={e}")