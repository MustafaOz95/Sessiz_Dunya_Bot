# 🔇 Sessiz Dünya Bot - Telegram Voice Moderation Bot

Telegram gruplarında sesli mesajları otomatik olarak metne çeviren ve uygunsuz içerik tespiti yapan moderasyon botu.

## 🚀 Özellikler

- 🎤 **Sesli Mesaj Analizi**: Whisper AI ile sesli mesajları metne çevirme
- 🚫 **İçerik Filtreleme**: Yasaklı kelime ve uygunsuz içerik tespiti
- ⚠️ **Uyarı Sistemi**: Kademeli uyarı ve ceza sistemi
- 🔇 **Otomatik Susturma**: Tekrarlayan ihlallerde otomatik mute
- 🚷 **Ban Sistemi**: Ağır ihlallerde gruptan çıkarma
- 📊 **Log Tutma**: Tüm ihlallerin JSON formatında kaydı

## 📋 Gereksinimler

- Python 3.9+
- FFmpeg (ses işleme için)
- Telegram Bot Token

## 🛠️ Kurulum

1. **Depoyu klonlayın:**
   ```bash
   git clone https://github.com/YOUR_USERNAME/Sessiz_Dunya_Bot.git
   cd Sessiz_Dunya_Bot
   ```

2. **Sanal ortam oluşturun (önerilen):**
   ```bash
   python -m venv venv
   # Windows
   venv\Scripts\activate
   # Linux/Mac
   source venv/bin/activate
   ```

3. **Gerekli paketleri yükleyin:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Ortam değişkenini ayarlayın:**
   ```bash
   # Windows
   set TELEGRAM_BOT_TOKEN=your_bot_token_here
   
   # Linux/Mac
   export TELEGRAM_BOT_TOKEN=your_bot_token_here
   ```
   
   Veya proje kök dizininde `.env` dosyası oluşturun:
   ```
   TELEGRAM_BOT_TOKEN=your_bot_token_here
   ```

## ▶️ Kullanım

Botu başlatmak için:
```bash
python bot/main.py
```

## 📁 Proje Yapısı

```
Sessiz_Dunya_Bot/
├── bot/
│   ├── main.py           # Ana bot dosyası
│   ├── punishments.py    # Ceza sistemi
│   └── handlers/         # Mesaj işleyicileri
├── config/
│   ├── config.py         # Yapılandırma ayarları
│   └── banned_words.txt  # Yasaklı kelimeler listesi
├── db/
│   └── database.py       # Veritabanı işlemleri
├── logs/
│   └── logger.py         # Loglama sistemi
├── moderation/
│   ├── analyzer.py       # İçerik analizi
│   └── moderation.py     # Moderasyon işlemleri
├── speech/
│   └── speech_to_text.py # Ses-metin dönüşümü
└── tests/                # Test dosyaları
```

## ⚙️ Yapılandırma

`config/config.py` dosyasında aşağıdaki ayarları değiştirebilirsiniz:

| Ayar | Varsayılan | Açıklama |
|------|------------|----------|
| `WHISPER_MODEL` | `base` | Whisper model boyutu (tiny, base, small, medium, large) |
| `WHISPER_LANGUAGE` | `tr` | Dil kodu |
| `WARN_LIMIT` | `3` | Susturma öncesi uyarı sayısı |
| `MUTE_DURATION_MINUTES` | `10` | Susturma süresi (dakika) |
| `MUTE_LIMIT` | `3` | Ban öncesi susturma sayısı |

## 📝 Lisans

Bu proje MIT lisansı altında lisanslanmıştır.

## 🤝 Katkıda Bulunma

1. Bu depoyu fork edin
2. Feature branch oluşturun (`git checkout -b feature/amazing-feature`)
3. Değişikliklerinizi commit edin (`git commit -m 'Add some amazing feature'`)
4. Branch'inizi push edin (`git push origin feature/amazing-feature`)
5. Pull Request açın
