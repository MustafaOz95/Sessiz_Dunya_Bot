from pathlib import Path
from typing import Set

def _load_banned_words() -> Set[str]:
    path = Path(__file__).parent / "config" / "banned_words.txt"
    if not path.exists():
        return set()
    words = set()
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            words.add(line.lower())
    return words

BANNED_WORDS = _load_banned_words()
