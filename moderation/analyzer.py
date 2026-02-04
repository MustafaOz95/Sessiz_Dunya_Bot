# Metin analizi ve yasaklı içerik tespiti
"""
Bu modül yazıya çevrilmiş metni analiz eder.

Kurallar:
- Küfür
- Hakaret
- Tehdit
- Cinsel içerik
- Nefret söylemi
- Terör / suç teşviki

Teknik:
- Önce keyword + regex
- Sonra seviye belirleme: 
  0 = temiz
  1 = hafif ihlal
  2 = ağır ihlal

Fonksiyon:
analyze_text(text: str) -> dict
Dönen değer:
{
  "level": int,
  "reason": str,
  "matched_words": list
}
"""

import re
from config.config import BANNED_WORDS

# Kategori bazlı anahtar kelimeler ve regexler
CATEGORIES = {
    "küfür": [
        r"\b(siktir|orospu|amk|piç|yarrak|göt|ananı|salak|aptal)\b"
    ],
    "hakaret": [
        r"\b(gerizekalı|salak|aptal|şerefsiz|yetersiz)\b"
    ],
    "tehdit": [
        r"\b(öldür|vururum|keserim|yakarım|intikam)\b"
    ],
    "cinsel içerik": [
        r"\b(seviş|seks|mastürbasyon|porno|fahişe)\b"
    ],
    "nefret söylemi": [
        r"\b(ırkçı|faşist|dinsiz|gavur|yobaz)\b"
    ],
    "terör/suç teşviki": [
        r"\b(bomba|silah|uyuşturucu|soygun|kaçak)\b"
    ]
}

def analyze_text(text: str) -> dict:
    matched = []
    reasons = set()
    level = 0

    # Kategori ve regex tabanlı analiz
    for category, patterns in CATEGORIES.items():
        for pattern in patterns:
            found = re.findall(pattern, text, re.IGNORECASE)
            if found:
                matched.extend(found)
                reasons.add(category)
                # Ağır ihlal kategorileri
                if category in ["tehdit", "terör/suç teşviki", "cinsel içerik"]:
                    level = max(level, 2)
                else:
                    level = max(level, 1)

    # BANNED_WORDS ile ek kontrol (sadece bağımsız kelime olarak)
    text_lower = text.lower()
    found_words = []
    for word in BANNED_WORDS:
        # Kelime sınırı kontrolü: sadece bağımsız kelime olarak geçiyorsa
        # \b = kelime sınırı (boşluk, noktalama, başlangıç/bitiş)
        pattern = r'\b' + re.escape(word) + r'\b'
        if re.search(pattern, text_lower):
            found_words.append(word)

    has_violation = bool(matched or found_words)

    if not has_violation:
        return {
            "level": 0,
            "reason": "temiz",
            "matched_words": [],
            "has_violation": False,
            "found_words": []
        }
    else:
        reason_str = ", ".join(reasons) if reasons else "banned_words"
        # matched ve found_words birleşik olarak dönebilir
        all_found = list(set(matched + found_words))
        return {
            "level": level if matched else 1,
            "reason": reason_str,
            "matched_words": matched,
            "has_violation": True,
            "found_words": all_found
        }
