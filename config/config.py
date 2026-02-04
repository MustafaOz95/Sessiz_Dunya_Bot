"""
Bot yapılandırma dosyası.
Cross-platform uyumlu (Windows / Linux / Termux)
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

# ============================================================
# PROJE YOLLARI
# ============================================================
# Proje kök dizini (config klasörünün bir üst dizini)
BASE_DIR = Path(__file__).resolve().parent.parent

# .env dosyası proje kök dizininde olmalı
ENV_FILE = BASE_DIR / ".env"

# ============================================================
# .ENV DOSYASINI YÜKLE
# ============================================================
# .env dosyasını yükle - override=True ile mevcut env değişkenlerini güncelle
if ENV_FILE.exists():
    load_dotenv(dotenv_path=ENV_FILE, override=True)
else:
    # .env yoksa varsayılan konumu dene (Termux uyumluluğu için)
    load_dotenv(override=True)

# ============================================================
# TOKEN DOĞRULAMA
# ============================================================
def _validate_token() -> str:
    """
    Telegram Bot Token'ı doğrular.
    Token yoksa veya geçersizse uygulamayı güvenli şekilde durdurur.
    """
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    
    if not token:
        print("\n" + "=" * 60)
        print("❌ HATA: TELEGRAM_BOT_TOKEN bulunamadı!")
        print("=" * 60)
        print("\n📋 Çözüm adımları:")
        print(f"   1. Proje dizininde .env dosyası oluşturun:")
        print(f"      📁 {ENV_FILE}")
        print("   2. Dosyaya şu satırı ekleyin:")
        print("      TELEGRAM_BOT_TOKEN=your_bot_token_here")
        print("   3. @BotFather'dan aldığınız token'ı yapıştırın")
        print("\n⚠️  GÜVENLİK: .env dosyasını asla GitHub'a yüklemeyin!")
        print("=" * 60 + "\n")
        sys.exit(1)
    
    # Token formatını kontrol et (basit doğrulama)
    if ":" not in token or len(token) < 40:
        print("\n" + "=" * 60)
        print("❌ HATA: TELEGRAM_BOT_TOKEN geçersiz format!")
        print("=" * 60)
        print("\n📋 Token formatı: 123456789:ABCdefGHIjklMNOpqrsTUVwxyz")
        print("   @BotFather'dan aldığınız token'ı kontrol edin.")
        print("=" * 60 + "\n")
        sys.exit(1)
    
    return token


# Bot token - .env dosyasından güvenli şekilde yüklenir
TOKEN = _validate_token()

# ============================================================
# DOSYA YOLLARI
# ============================================================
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

# ============================================================
# WHISPER AYARLARI
# ============================================================
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "base")  # tiny, base, small, medium, large
WHISPER_LANGUAGE = os.getenv("WHISPER_LANGUAGE", "tr")

# ============================================================
# CEZA AYARLARI
# ============================================================
# 3 uyarıdan sonra susturma uygulanacak
WARN_LIMIT = int(os.getenv("WARN_LIMIT", "3"))
MUTE_DURATION_MINUTES = int(os.getenv("MUTE_DURATION_MINUTES", "10"))

# 3 susturmadan sonra gruptan çıkarma (ban) uygulanacak
MUTE_LIMIT = int(os.getenv("MUTE_LIMIT", "3"))


# ============================================================
# ORTAM DOĞRULAMA (DEBUG)
# ============================================================
def verify_environment() -> bool:
    """
    Ortam değişkenlerinin doğru yüklendiğini test eder.
    Debug amaçlı kullanılabilir.
    """
    checks = {
        "TOKEN": bool(TOKEN and len(TOKEN) > 40),
        "BASE_DIR": BASE_DIR.exists(),
        "ENV_FILE": ENV_FILE.exists(),
    }
    
    all_passed = all(checks.values())
    
    if os.getenv("DEBUG_ENV", "").lower() == "true":
        print("\n🔍 Ortam Doğrulama:")
        for key, status in checks.items():
            icon = "✅" if status else "❌"
            print(f"   {icon} {key}")
        print()
    
    return all_passed
