"""
Loglama modülü.
Tüm bot aktivitelerini ve ihlalleri loglar.
"""

import json
import logging
import os
import threading
from pathlib import Path
from datetime import datetime

# Log dizini ve dosyası
LOG_DIR = Path(__file__).parent
LOG_FILE = LOG_DIR / "moderation.log"
LOG_DIR.mkdir(exist_ok=True)

# JSON ihlal logu
VIOLATION_JSON_FILE = LOG_DIR / "violations.json"
_json_lock = threading.Lock()

# Bot log dosyası
BOT_LOG_FILE = LOG_DIR / "bot.log"

# Logger yapılandırması
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    encoding="utf-8",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)


def log_event(user_id: int, text: str, status: str):
    """
    Moderasyon ve bot aktivitelerini loglar.
    
    Args:
        user_id: Kullanıcı ID'si
        text: Olay/metin
        status: Olay durumu (text_received, voice_received, vb.)
    """
    timestamp = datetime.now().isoformat()
    log_message = f"[{timestamp}] user={user_id} | status={status} | text='{text[:100] if text else ''}'"
    logger.info(log_message)


def log_violation(user_id: int, text: str, words: list):
    """
    İçerik ihlali durumlarını loglar.
    
    Args:
        user_id: Kullanıcı ID'si
        text: Mesaj içeriği
        words: Tespit edilen yasaklı kelimeler
    """
    timestamp = datetime.now().isoformat()
    words_str = ', '.join(words) if isinstance(words, list) else str(words)
    log_message = f"[{timestamp}] 🚨 VIOLATION | user={user_id} | words={words_str} | text={text[:150] if text else ''}"
    logger.warning(log_message)


def log_action(user_id: int, action: str, reason: str = ""):
    """
    Ceza işlemlerini loglar.
    
    Args:
        user_id: Kullanıcı ID'si
        action: İşlem türü (warn, mute, ban)
        reason: İşlem sebebi
    """
    timestamp = datetime.now().isoformat()
    log_message = f"[{timestamp}] ⚠️ ACTION | user={user_id} | action={action} | reason={reason}"
    logger.info(log_message)


def log_violation_json(user_id: int, username: str, chat_id: int, text: str, words: list, source: str):
    """
    Yasaklı içerik tespitlerini JSON formatında saklar.
    Thread-safe olarak violations.json dosyasına ekler.
    """
    timestamp = datetime.now().isoformat()
    entry = {
        "timestamp": timestamp,
        "user_id": user_id,
        "username": username,
        "chat_id": chat_id,
        "source": source,
        "words": words or [],
        "text": text[:500] if text else ""
    }

    with _json_lock:
        existing = []
        if VIOLATION_JSON_FILE.exists():
            try:
                with VIOLATION_JSON_FILE.open(encoding="utf-8") as f:
                    existing = json.load(f)
            except Exception:
                existing = []

        existing.append(entry)

        with VIOLATION_JSON_FILE.open("w", encoding="utf-8") as f:
            json.dump(existing, f, ensure_ascii=False, indent=2)
