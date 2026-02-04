"""
Bot yapılandırma dosyası.
"""

import os
from pathlib import Path

# Bot token - Çevre değişkeninden alınır
# .env dosyasında TELEGRAM_BOT_TOKEN=your_token_here şeklinde tanımlayın
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")

# Veritabanı yolu
BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "db" / "database.db"
LOG_PATH = BASE_DIR / "logs" / "bot.log"

# Yasaklı kelimeler listesi
BANNED_WORDS_FILE = Path(__file__).parent / "banned_words.txt"

try:
    with open(BANNED_WORDS_FILE, encoding="utf-8") as f:
        BANNED_WORDS = [
            line.strip().lower() 
            for line in f 
            if line.strip() and not line.startswith("#")
        ]
except FileNotFoundError:
    BANNED_WORDS = []

# Whisper ayarları
WHISPER_MODEL = "base"  # tiny, base, small, medium, large
WHISPER_LANGUAGE = "tr"

# Ceza ayarları
# 3 uyarıdan sonra susturma uygulanacak
WARN_LIMIT = 3
MUTE_DURATION_MINUTES = 10

# 3 susturmadan sonra gruptan çıkarma (ban) uygulanacak
MUTE_LIMIT = 3
