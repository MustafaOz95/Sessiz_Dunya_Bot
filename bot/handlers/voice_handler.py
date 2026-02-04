"""
Voice handler modülü.
Ses dosyasını yazıya çevirir, analiz eder, gerekirse ceza uygular.
"""

import os
import logging
from telegram import Update
from telegram.ext import ContextTypes

from speech.speech_to_text import speech_to_text
from moderation.analyzer import analyze_text
from bot.punishments import punish_user, is_user_admin
from logs.logger import log_event, log_violation, log_violation_json
from db.database import log_violation as db_log_violation, increment_warning

logger = logging.getLogger(__name__)


async def handle_voice_or_audio(update: Update, context: ContextTypes.DEFAULT_TYPE, file_path: str):
    """
    Ses dosyasını yazıya çevirir, analiz eder, gerekirse ceza uygular.
    
    Args:
        update: Telegram update objesi
        context: Telegram context objesi
        file_path: İndirilmiş ses dosyasının yolu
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
            logger.warning(
                f"🚨 Yasaklı kelime tespit edildi | user_id={user_id} | words={analysis['found_words']}"
            )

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
                logger.info(f"ℹ️ Yönetici ihlali, ceza uygulanmadı | user_id={user_id}")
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
