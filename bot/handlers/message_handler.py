import os
import tempfile
import logging
from datetime import datetime
from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.voice_handler import handle_voice_or_audio

logger = logging.getLogger(__name__)

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Telegram'dan gelen SADECE voice / audio mesajları yakalar.
    Dosyayı indirir ve ses işleme hattına gönderir.
    """

    if not update.message:
        return

    voice = update.message.voice
    audio = update.message.audio

    if not voice and not audio:
        return  # Diğer mesajları görmezden gel

    try:
        file_obj = voice or audio
        file_id = file_obj.file_id
        user_id = update.message.from_user.id

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        ext = ".ogg" if voice else ".mp3"
        filename = f"{user_id}_{timestamp}{ext}"

        temp_dir = tempfile.gettempdir()
        file_path = os.path.join(temp_dir, filename)

        logger.info(f"🎧 Ses mesajı yakalandı | user_id={user_id}")

        tg_file = await context.bot.get_file(file_id)
        await tg_file.download_to_drive(file_path)

        logger.info(f"📥 Dosya indirildi: {file_path}")

        # SES → TEXT → ANALİZ → CEZA
        await handle_voice_or_audio(update, context, file_path)

    except Exception as e:
        logger.exception("❌ Ses mesajı işlenirken hata oluştu")
