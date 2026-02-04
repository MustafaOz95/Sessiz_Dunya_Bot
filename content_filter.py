import re
from banned_words import BANNED_WORDS

def contains_banned_words(text: str) -> bool:
    """
    Metinde yasaklı kelime olup olmadığını kontrol eder.
    Sadece bağımsız kelime olarak geçen yasaklı kelimeleri tespit eder.
    Örnek: "am" yasaklı ise "amca" tetiklemez, sadece "am" tetikler.
    """
    text_lower = text.lower()
    for word in BANNED_WORDS:
        # Kelime sınırı kontrolü: \b = kelime sınırı
        pattern = r'\b' + re.escape(word) + r'\b'
        if re.search(pattern, text_lower):
            return True
    return False
