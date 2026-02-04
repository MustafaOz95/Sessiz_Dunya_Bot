"""
Ses dosyasını metne çevirme modülü.
OpenAI Whisper kullanarak ses dosyalarını Türkçe yazıya çevirir.
"""

import os
import string
import logging

logger = logging.getLogger(__name__)

# Whisper modeli - lazy loading
_model = None


def _get_model():
    """Whisper modelini lazy load eder."""
    global _model
    if _model is None:
        try:
            import whisper
            logger.info("🔄 Whisper modeli yükleniyor...")
            _model = whisper.load_model("base")  # base, small, medium, large
            logger.info("✅ Whisper modeli yüklendi")
        except ImportError:
            logger.error("❌ Whisper modülü bulunamadı! pip install openai-whisper")
            raise
        except Exception as e:
            logger.error(f"❌ Whisper modeli yüklenemedi: {e}")
            raise
    return _model


def clean_text(text: str) -> str:
    """Metni temizler: küçük harf, noktalama kaldırma."""
    if not text:
        return ""
    text = text.lower()
    text = text.translate(str.maketrans('', '', string.punctuation))
    return text.strip()


def speech_to_text(audio_path: str) -> str | None:
    """
    Verilen ses dosyasını yazıya çevirir.
    
    Args:
        audio_path: Ses dosyasının yolu
        
    Returns:
        Çözümlenmiş metin veya None (hata durumunda)
    """
    if not os.path.exists(audio_path):
        logger.error(f"❌ Ses dosyası bulunamadı: {audio_path}")
        return None

    try:
        model = _get_model()
        
        logger.info(f"🎤 Ses dosyası işleniyor: {audio_path}")
        
        result = model.transcribe(
            audio_path,
            language="tr",
            fp16=False,
            verbose=False
        )
        
        text = result.get("text", "").strip()
        
        if text:
            logger.info(f"✅ Ses başarıyla çözümlendi: {text[:50]}...")
        else:
            logger.warning("⚠️ Ses dosyasından metin çıkarılamadı")
            
        return text
        
    except Exception as e:
        logger.exception(f"❌ Speech-to-text hatası: {e}")
        return None


def transcribe_audio(file_path: str) -> str | None:
    """
    Ses dosyasını yazıya çevirir ve temizler.
    
    Args:
        file_path: Ses dosyasının yolu
        
    Returns:
        Temizlenmiş metin veya None
    """
    try:
        text = speech_to_text(file_path)
        if text:
            return clean_text(text)
        return None
    except Exception as e:
        logger.exception(f"❌ Transcribe hatası: {e}")
        return None
