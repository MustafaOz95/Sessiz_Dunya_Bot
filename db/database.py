"""
SQLite tabanlı veri tabanı işlemleri.
Kullanıcı uyarıları, ihlaller ve aksiyonları kaydeder.
"""

import sqlite3
import threading
import os
from datetime import datetime
from pathlib import Path

# Veritabanı yolu - proje kök dizinine göre
_BASE_DIR = Path(__file__).resolve().parent.parent
_DB_DIR = _BASE_DIR / "db"
_DB_DIR.mkdir(exist_ok=True)
_DB_PATH = _DB_DIR / "database.db"

_lock = threading.Lock()


def _get_conn():
    """Thread-safe bağlantı oluşturur."""
    conn = sqlite3.connect(str(_DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _init_db():
    """Veritabanı tablolarını oluşturur."""
    with _lock:
        conn = _get_conn()
        cursor = conn.cursor()
        
        # Kullanıcılar tablosu
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                warning_count INTEGER DEFAULT 0,
                mute_count INTEGER DEFAULT 0,
                created_at TEXT,
                updated_at TEXT
            )
        """)
        
        # Mevcut tabloya mute_count kolonu ekle (varsa atla)
        try:
            cursor.execute("ALTER TABLE users ADD COLUMN mute_count INTEGER DEFAULT 0")
        except sqlite3.OperationalError:
            pass  # Kolon zaten var
        
        # İhlaller tablosu
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS violations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                text TEXT,
                level INTEGER,
                timestamp TEXT,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        """)
        
        # Aksiyonlar tablosu
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS actions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                action TEXT,
                reason TEXT,
                timestamp TEXT,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        """)
        
        conn.commit()
        conn.close()


# Başlangıçta tabloları oluştur
_init_db()


def log_violation(user_id: int, text: str, level: int):
    """
    İhlal kaydı ekler.
    
    Args:
        user_id: Kullanıcı ID'si
        text: İhlal içeren metin
        level: İhlal seviyesi (1: hafif, 2: ağır)
    """
    with _lock:
        conn = _get_conn()
        cursor = conn.cursor()
        timestamp = datetime.now().isoformat()
        cursor.execute(
            "INSERT INTO violations (user_id, text, level, timestamp) VALUES (?, ?, ?, ?)",
            (user_id, text[:500], level, timestamp)
        )
        conn.commit()
        conn.close()


def get_user_violations(user_id: int) -> list:
    """Kullanıcının tüm ihlallerini döndürür."""
    with _lock:
        conn = _get_conn()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM violations WHERE user_id = ? ORDER BY timestamp DESC",
            (user_id,)
        )
        results = cursor.fetchall()
        conn.close()
        return [dict(row) for row in results]


def log_action(user_id: int, action: str, reason: str):
    """
    Aksiyon kaydı ekler.
    
    Args:
        user_id: Kullanıcı ID'si
        action: Aksiyon türü (warn, mute, ban)
        reason: Aksiyon sebebi
    """
    with _lock:
        conn = _get_conn()
        cursor = conn.cursor()
        timestamp = datetime.now().isoformat()
        cursor.execute(
            "INSERT INTO actions (user_id, action, reason, timestamp) VALUES (?, ?, ?, ?)",
            (user_id, action, reason[:500], timestamp)
        )
        conn.commit()
        conn.close()


def get_warning_count(user_id: int) -> int:
    """Kullanıcının uyarı sayısını döndürür."""
    with _lock:
        conn = _get_conn()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT warning_count FROM users WHERE user_id = ?",
            (user_id,)
        )
        result = cursor.fetchone()
        conn.close()
        return result["warning_count"] if result else 0


def increment_warning(user_id: int, username: str = None) -> int:
    """
    Kullanıcının uyarı sayısını artırır.
    
    Args:
        user_id: Kullanıcı ID'si
        username: Kullanıcı adı
        
    Returns:
        Yeni uyarı sayısı
    """
    with _lock:
        conn = _get_conn()
        cursor = conn.cursor()
        timestamp = datetime.now().isoformat()
        
        cursor.execute(
            "SELECT warning_count FROM users WHERE user_id = ?",
            (user_id,)
        )
        result = cursor.fetchone()
        
        if result:
            new_count = result["warning_count"] + 1
            cursor.execute(
                "UPDATE users SET warning_count = ?, username = ?, updated_at = ? WHERE user_id = ?",
                (new_count, username, timestamp, user_id)
            )
        else:
            new_count = 1
            cursor.execute(
                "INSERT INTO users (user_id, username, warning_count, created_at, updated_at) VALUES (?, ?, 1, ?, ?)",
                (user_id, username, timestamp, timestamp)
            )
        
        conn.commit()
        conn.close()
        return new_count


def reset_warnings(user_id: int):
    """Kullanıcının uyarılarını sıfırlar."""
    with _lock:
        conn = _get_conn()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE users SET warning_count = 0 WHERE user_id = ?",
            (user_id,)
        )
        conn.commit()
        conn.close()


def get_mute_count(user_id: int) -> int:
    """Kullanıcının susturma sayısını döndürür."""
    with _lock:
        conn = _get_conn()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT mute_count FROM users WHERE user_id = ?",
            (user_id,)
        )
        result = cursor.fetchone()
        conn.close()
        return result["mute_count"] if result and result["mute_count"] else 0


def increment_mute_count(user_id: int, username: str = None) -> int:
    """
    Kullanıcının susturma sayısını artırır.
    
    Args:
        user_id: Kullanıcı ID'si
        username: Kullanıcı adı
        
    Returns:
        Yeni susturma sayısı
    """
    with _lock:
        conn = _get_conn()
        cursor = conn.cursor()
        timestamp = datetime.now().isoformat()
        
        cursor.execute(
            "SELECT mute_count FROM users WHERE user_id = ?",
            (user_id,)
        )
        result = cursor.fetchone()
        
        if result:
            new_count = (result["mute_count"] or 0) + 1
            cursor.execute(
                "UPDATE users SET mute_count = ?, username = ?, updated_at = ? WHERE user_id = ?",
                (new_count, username, timestamp, user_id)
            )
        else:
            new_count = 1
            cursor.execute(
                "INSERT INTO users (user_id, username, warning_count, mute_count, created_at, updated_at) VALUES (?, ?, 0, 1, ?, ?)",
                (user_id, username, timestamp, timestamp)
            )
        
        conn.commit()
        conn.close()
        return new_count


def reset_mute_count(user_id: int):
    """Kullanıcının susturma sayısını sıfırlar."""
    with _lock:
        conn = _get_conn()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE users SET mute_count = 0 WHERE user_id = ?",
            (user_id,)
        )
        conn.commit()
        conn.close()


def get_user_stats(user_id: int) -> dict:
    """Kullanıcının istatistiklerini döndürür."""
    with _lock:
        conn = _get_conn()
        cursor = conn.cursor()
        
        # Kullanıcı bilgisi
        cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        user = cursor.fetchone()
        
        # İhlal sayısı
        cursor.execute("SELECT COUNT(*) as count FROM violations WHERE user_id = ?", (user_id,))
        violations = cursor.fetchone()
        
        # Aksiyon sayısı
        cursor.execute("SELECT COUNT(*) as count FROM actions WHERE user_id = ?", (user_id,))
        actions = cursor.fetchone()
        
        conn.close()
        
        return {
            "user": dict(user) if user else None,
            "violation_count": violations["count"] if violations else 0,
            "action_count": actions["count"] if actions else 0
        }
