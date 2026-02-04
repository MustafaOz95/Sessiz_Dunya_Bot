"""
Sessiz Dünya Bot - Ana modül
Telegram üzerinden gelen mesajları izler, yasaklı içerik tespit eder ve cezalandırır.
"""

import sys
import os
import logging

# Proje kök dizinini Python path'e ekle
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from telegram import Update
from telegram.ext import Application, MessageHandler, CommandHandler, filters, ContextTypes

from config.config import TOKEN
from bot.handlers.handlers import handle_message
from bot.handlers.commands import get_all_commands
from db.database import _init_db

logger = logging.getLogger(__name__)


def setup_logging():
    """Logging yapılandırması."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler("logs/bot.log", encoding="utf-8")
        ]
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Bot başlangıç komutu."""
    user = update.message.from_user
    logger.info(f"👤 /start komutu | user_id={user.id} | username={user.username}")
    await update.message.reply_text(
        "🌍 Sessiz Dünya Bot aktif!\n\n"
        "Bu bot, gruplardaki yazılı ve sesli mesajları izler.\n"
        "Yasaklı içerik tespit edilirse kullanıcı cezalandırılır.\n\n"
        "📋 Komutları görmek için /komutlar yazın."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Yardım komutu."""
    await update.message.reply_text(
        "📖 Sessiz Dünya Bot Yardım\n\n"
        "Bu bot otomatik olarak:\n"
        "• Yazılı mesajları analiz eder\n"
        "• Sesli mesajları yazıya çevirir ve analiz eder\n"
        "• Yasaklı içerik tespit ederse uyarır\n"
        "• 3 uyarıdan sonra susturur\n"
        "• 3 susturmadan sonra gruptan yasaklar\n\n"
        "📋 Tüm komutlar için /komutlar yazın."
    )


async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Hata yakalayıcı."""
    logger.error(f"❌ Hata oluştu: {context.error}")


def load_commands(app):
    """
    commands.py dosyasından tüm komutları otomatik olarak yükler.
    Yeni komut eklemek için sadece commands.py dosyasına ekleme yapmanız yeterli.
    """
    commands = get_all_commands()
    loaded = 0
    
    for cmd_name, cmd_info in commands.items():
        handler = CommandHandler(cmd_name, cmd_info["handler"])
        app.add_handler(handler)
        loaded += 1
        logger.info(f"📌 Komut yüklendi: /{cmd_name} (admin_only={cmd_info['admin_only']})")
    
    logger.info(f"✅ Toplam {loaded} özel komut yüklendi")
    return loaded


def main():
    """Bot ana fonksiyonu."""
    setup_logging()
    
    # Ortam değişkenlerini doğrula (opsiyonel debug çıktısı)
    from config.config import verify_environment
    verify_environment()
    
    # Veritabanını başlat
    try:
        _init_db()
        logger.info("✅ Veritabanı başlatıldı")
    except Exception as e:
        logger.error(f"❌ Veritabanı başlatılamadı: {e}")

    # Token kontrolü (config.py'de zaten doğrulandı, burada ekstra güvenlik)
    if not TOKEN:
        logger.error("❌ TOKEN bulunamadı! .env dosyasını kontrol edin.")
        return

    # Uygulama oluştur
    app = Application.builder().token(TOKEN).build()

    # Temel komut handler'ları
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    
    # Özel komutları yükle (commands.py'den)
    load_commands(app)

    # Mesaj handler'ı - Text, Voice ve Audio mesajlarını yakala
    app.add_handler(
        MessageHandler(
            (filters.TEXT & ~filters.COMMAND) | filters.VOICE | filters.AUDIO,
            handle_message
        )
    )

    # Hata handler'ı
    app.add_error_handler(error_handler)

    logger.info("✅ Sessiz Dünya Bot başlatıldı.")
    logger.info("🔄 Mesajlar dinleniyor...")
    
    # Polling başlat
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()