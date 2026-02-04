"""
Yönetici komutları modülü.
Bu dosyaya eklenen tüm komutlar otomatik olarak bota yüklenir.

Yeni komut eklemek için:
1. async def komut_adi(update, context) şeklinde fonksiyon tanımlayın
2. Fonksiyonun hemen üstüne @register_command("komut_adi") dekoratörü ekleyin
3. Bot otomatik olarak yeni komutu tanıyacaktır
"""

import logging
from datetime import datetime, timedelta
from telegram import Update, ChatPermissions
from telegram.ext import ContextTypes, CommandHandler
from telegram.constants import ChatMemberStatus, ChatType

logger = logging.getLogger(__name__)

# Kayıtlı komutları tutan sözlük
_registered_commands = {}


def register_command(command_name: str, admin_only: bool = False):
    """
    Komut kaydedici dekoratör.
    
    Args:
        command_name: Komutun adı (örn: "unmute" -> /unmute)
        admin_only: Sadece yöneticiler kullanabilir mi?
    """
    def decorator(func):
        _registered_commands[command_name] = {
            "handler": func,
            "admin_only": admin_only
        }
        return func
    return decorator


def get_all_commands():
    """Kayıtlı tüm komutları döndürür."""
    return _registered_commands


async def is_admin(update: Update, context: ContextTypes.DEFAULT_TYPE, check_restrict_permission: bool = False) -> bool:
    """
    Komutu çağıran kişinin yönetici veya kurucu olup olmadığını kontrol eder.
    
    ÖNCEKİ SORUN: member.status string dönüşümü güvenilir değildi.
    python-telegram-bot v20+'da status bir ChatMemberStatus enum'udur,
    doğrudan enum karşılaştırması yapılmalıdır.
    
    Args:
        update: Telegram update objesi
        context: Telegram context objesi  
        check_restrict_permission: True ise can_restrict_members yetkisini de kontrol eder
    """
    user_id = update.effective_user.id
    chat = update.effective_chat
    
    logger.info(f"🔐 Yetki kontrolü başladı | user_id={user_id} | chat_id={chat.id} | chat_type={chat.type}")
    
    # Özel sohbette herkes admin sayılır
    if chat.type == ChatType.PRIVATE:
        logger.info(f"✅ Özel sohbet, yetki verildi | user_id={user_id}")
        return True
    
    # Anonim yönetici kontrolü (GroupAnonymousBot ID = 1087968824)
    # Telegram'da "Anonim yönetici olarak gönder" seçeneği açıkken mesaj atan yöneticiler
    # NOT: Bu kullanıcı gerçek bir admin değil, sadece anonim mesaj proxy'si
    if user_id == 1087968824:
        logger.info(f"✅ Anonim yönetici tespit edildi | user_id={user_id}")
        return True
    
    # Telegram Channel Bot (777000) - Kanal mesajları için
    if user_id == 777000:
        logger.info(f"✅ Telegram kanalı tespit edildi | user_id={user_id}")
        return True
    
    try:
        member = await context.bot.get_chat_member(chat.id, user_id)
        
        # python-telegram-bot v20+: status bir ChatMemberStatus enum'udur
        # Doğrudan enum karşılaştırması yapılmalı (string dönüşümü güvenilir değil)
        status = member.status
        
        logger.info(f"🔍 Üyelik durumu | user_id={user_id} | status={status} | type={type(status)}")
        
        # CREATOR (OWNER) - Tüm yetkilere sahip, doğrudan geç
        if status == ChatMemberStatus.OWNER:
            logger.info(f"✅ KURUCU tespit edildi | user_id={user_id}")
            return True
        
        # ADMINISTRATOR - Yetkileri kontrol et
        if status == ChatMemberStatus.ADMINISTRATOR:
            # Kısıtlama yetkisi kontrolü gerekiyorsa
            if check_restrict_permission:
                can_restrict = getattr(member, 'can_restrict_members', False)
                logger.info(f"🔍 Yönetici yetkileri | user_id={user_id} | can_restrict_members={can_restrict}")
                if not can_restrict:
                    logger.warning(f"⚠️ Yönetici can_restrict_members yetkisine sahip değil | user_id={user_id}")
                    return False
            
            logger.info(f"✅ YÖNETİCİ tespit edildi | user_id={user_id}")
            return True
        
        # Diğer durumlar: MEMBER, LEFT, KICKED, RESTRICTED - yetkisiz
        logger.info(f"⛔ Yetki reddedildi | user_id={user_id} | status={status}")
        return False
        
    except Exception as e:
        logger.error(f"❌ Yönetici kontrolü hatası | user_id={user_id} | error={e}")
        return False


async def get_target_user_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Hedef kullanıcı ID'sini ve adını belirler.
    Reply, user_id, @username veya text_mention ile çalışır.
    Returns: (user_id, user_name) veya (None, None)
    """
    # 1. Reply ile kullanıldıysa
    if update.message.reply_to_message:
        target = update.message.reply_to_message.from_user
        return target.id, target.first_name or target.username or str(target.id)
    
    # 2. Mesajdaki mention entity'lerini kontrol et (@username veya text_mention)
    if update.message.entities:
        for entity in update.message.entities:
            # text_mention - kullanıcı adı olmayan kullanıcılar için (direkt user objesi var)
            if entity.type == "text_mention" and entity.user:
                user = entity.user
                return user.id, user.first_name or user.username or str(user.id)
            
            # mention - @username formatı
            if entity.type == "mention":
                # Entity'den username'i çıkar
                username = update.message.text[entity.offset:entity.offset + entity.length]
                if username.startswith("@"):
                    username = username[1:]
                
                # Username ile chat member'ı bulmayı dene
                try:
                    # Grup üyeleri arasında ara
                    chat_id = update.effective_chat.id
                    # getChatMember username ile çalışmaz, o yüzden farklı yöntem kullanacağız
                    # Grup yöneticilerini al ve username'e göre eşleştir
                    admins = await context.bot.get_chat_administrators(chat_id)
                    for admin in admins:
                        if admin.user.username and admin.user.username.lower() == username.lower():
                            return admin.user.id, admin.user.first_name or f"@{username}"
                    
                    # Yöneticiler arasında bulunamazsa, username'i döndür (işlem yapılamaz uyarısı verilecek)
                    logger.warning(f"⚠️ Username bulunamadı: @{username}")
                except Exception as e:
                    logger.error(f"❌ Username arama hatası: {e}")
                
                return None, f"@{username}"
    
    # 3. Argüman verilmişse
    if context.args:
        arg = context.args[0]
        
        # @username formatı (entity olarak yakalanmadıysa)
        if arg.startswith("@"):
            username = arg[1:].lower()
            
            # Grup üyeleri arasında ara
            try:
                chat_id = update.effective_chat.id
                admins = await context.bot.get_chat_administrators(chat_id)
                for admin in admins:
                    if admin.user.username and admin.user.username.lower() == username.lower():
                        return admin.user.id, admin.user.first_name or f"@{username}"
            except Exception as e:
                logger.error(f"❌ Username arama hatası: {e}")
            
            return None, f"@{username}"
        
        # user_id formatı
        try:
            user_id = int(arg)
            return user_id, str(user_id)
        except ValueError:
            return None, None
    
    return None, None


async def check_target_restrictions(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int, user_name: str) -> tuple[bool, str]:
    """
    Hedef kullanıcının kısıtlanıp kısıtlanamayacağını kontrol eder.
    
    Returns:
        (can_restrict, error_message) - Kısıtlanabilirse (True, ""), değilse (False, "hata mesajı")
    """
    chat_id = update.effective_chat.id
    bot_id = context.bot.id
    
    # Kendini kısıtlamaya çalışıyorsa
    if user_id == update.effective_user.id:
        return False, "❌ Kendinizi kısıtlayamazsınız!"
    
    # Botu kısıtlamaya çalışıyorsa
    if user_id == bot_id:
        return False, "❌ Beni kısıtlayamazsınız! 🤖"
    
    try:
        target_member = await context.bot.get_chat_member(chat_id, user_id)
        # Doğrudan enum karşılaştırması (string dönüşümü değil)
        target_status = target_member.status
        
        logger.info(f"🔍 Hedef kullanıcı durumu | user_id={user_id} | status={target_status}")
        
        # Grup sahibi (OWNER) kısıtlanamaz
        if target_status == ChatMemberStatus.OWNER:
            return False, f"❌ {user_name} grup sahibi!\n\n👑 Grup sahibi kısıtlanamaz."
        
        # Yönetici kısıtlanamaz (bot yetkisine bağlı)
        if target_status == ChatMemberStatus.ADMINISTRATOR:
            return False, f"❌ {user_name} bir yönetici!\n\n👑 Yöneticiler kısıtlanamaz.\n💡 Önce yöneticilikten alın."
        
        return True, ""
        
    except Exception as e:
        logger.error(f"❌ Hedef kullanıcı kontrol hatası: {e}")
        # Kullanıcı bulunamazsa devam et, Telegram kendi hatasını verir
        return True, ""


# ============================================================
# YÖNETİCİ KOMUTLARI - Aşağıya yeni komutlar ekleyebilirsiniz
# ============================================================

@register_command("unmute", admin_only=True)
async def unmute_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Kullanıcının susturmasını kaldırır.
    Kullanım: /unmute user_id veya mesaja reply atarak /unmute
    """
    logger.info(f"📨 /unmute komutu alındı | from={update.effective_user.id}")
    
    if not await is_admin(update, context):
        await update.message.reply_text("⛔ Bu komutu sadece yöneticiler kullanabilir.")
        return
    
    user_id, user_name = await get_target_user_id(update, context)
    
    if user_id is None:
        if user_name and user_name.startswith("@"):
            await update.message.reply_text(
                f"⚠️ {user_name} kullanıcısı bulunamadı veya grupta yönetici değil.\n\n"
                f"💡 Alternatif yöntemler:\n"
                f"• Kullanıcının mesajına reply atarak /unmute\n"
                f"• /unmute 123456789 (user_id ile)"
            )
        else:
            await update.message.reply_text(
                "❓ Kullanım:\n"
                "• Mesaja reply atarak /unmute\n"
                "• /unmute @kullaniciadi\n"
                "• /unmute 123456789 (user_id ile)"
            )
        return
    
    # Hedef kullanıcı kısıtlanabilir mi kontrol et
    can_restrict, error_msg = await check_target_restrictions(update, context, user_id, user_name)
    if not can_restrict:
        await update.message.reply_text(error_msg)
        return
    
    chat_id = update.effective_chat.id
    
    try:
        permissions = ChatPermissions(
            can_send_messages=True,
            can_send_audios=True,
            can_send_documents=True,
            can_send_photos=True,
            can_send_videos=True,
            can_send_video_notes=True,
            can_send_voice_notes=True,
            can_send_polls=True,
            can_send_other_messages=True,
            can_add_web_page_previews=True,
        )
        
        await context.bot.restrict_chat_member(chat_id, user_id, permissions=permissions)
        
        from db.database import log_action
        admin_name = update.effective_user.first_name or update.effective_user.username
        log_action(user_id, "unmute", f"Yönetici tarafından kaldırıldı: {admin_name}")
        
        await update.message.reply_text(f"✅ {user_name} kullanıcısının susturması kaldırıldı.")
        logger.info(f"🔊 Unmute başarılı | user_id={user_id} | admin={update.effective_user.id}")
        
    except Exception as e:
        error_msg = str(e).lower()
        logger.error(f"❌ Unmute hatası: {e}")
        
        if "not enough rights" in error_msg or "admin" in error_msg or "yetkili" in error_msg:
            await update.message.reply_text(
                "❌ Susturma kaldırılamadı!\n\n"
                "🤖 Botun 'Üyeleri kısıtlama' yetkisi yok.\n"
                "💡 Lütfen bota yönetici yetkisi verin."
            )
        else:
            await update.message.reply_text(f"❌ Susturma kaldırılamadı: {e}")


@register_command("unban", admin_only=True)
async def unban_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Kullanıcının banını kaldırır.
    Kullanım: /unban user_id
    """
    logger.info(f"📨 /unban komutu alındı | from={update.effective_user.id}")
    
    if not await is_admin(update, context):
        await update.message.reply_text("⛔ Bu komutu sadece yöneticiler kullanabilir.")
        return
    
    user_id, user_name = await get_target_user_id(update, context)
    
    if user_id is None:
        if user_name and user_name.startswith("@"):
            await update.message.reply_text(
                f"⚠️ {user_name} kullanıcısı bulunamadı.\n\n"
                f"💡 Banlı kullanıcının ID'sini kullanın:\n"
                f"• /unban 123456789"
            )
        else:
            await update.message.reply_text(
                "❓ Kullanım:\n"
                "• /unban @kullaniciadi\n"
                "• /unban 123456789 (user_id ile)\n\n"
                "💡 Banlı kullanıcının ID'sini bulmak için\n"
                "bot loglarını kontrol edin."
            )
        return
    
    # Hedef kullanıcı kısıtlanabilir mi kontrol et
    can_restrict, error_msg = await check_target_restrictions(update, context, user_id, user_name)
    if not can_restrict:
        await update.message.reply_text(error_msg)
        return
    
    chat_id = update.effective_chat.id
    
    try:
        await context.bot.unban_chat_member(chat_id, user_id, only_if_banned=True)
        
        from db.database import log_action, reset_warnings, reset_mute_count
        admin_name = update.effective_user.first_name or update.effective_user.username
        log_action(user_id, "unban", f"Yönetici tarafından kaldırıldı: {admin_name}")
        reset_warnings(user_id)
        reset_mute_count(user_id)
        
        await update.message.reply_text(
            f"✅ {user_name} kullanıcısının banı kaldırıldı.\n"
            f"📊 Uyarı ve susturma sayaçları sıfırlandı."
        )
        logger.info(f"🔓 Unban başarılı | user_id={user_id} | admin={update.effective_user.id}")
        
    except Exception as e:
        error_msg = str(e).lower()
        logger.error(f"❌ Unban hatası: {e}")
        
        if "not enough rights" in error_msg or "admin" in error_msg or "yetkili" in error_msg:
            await update.message.reply_text(
                "❌ Ban kaldırılamadı!\n\n"
                "🤖 Botun 'Üyeleri kısıtlama' yetkisi yok.\n"
                "💡 Lütfen bota yönetici yetkisi verin."
            )
        else:
            await update.message.reply_text(f"❌ Ban kaldırılamadı: {e}")


@register_command("resetwarn", admin_only=True)
async def resetwarn_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Kullanıcının uyarı ve susturma sayaçlarını sıfırlar.
    Kullanım: /resetwarn user_id veya mesaja reply
    """
    logger.info(f"📨 /resetwarn komutu alındı | from={update.effective_user.id}")
    
    if not await is_admin(update, context):
        await update.message.reply_text(
            "⛔ Bu komutu kullanma yetkiniz yok.\n\n"
            "📌 Gereksinimler:\n"
            "• Grup yöneticisi veya kurucu olmalısınız\n\n"
            "💡 Grup sahibinden bu yetkileri isteyebilirsiniz."
        )
        return
    
    user_id, user_name = await get_target_user_id(update, context)
    
    if user_id is None:
        if user_name and user_name.startswith("@"):
            await update.message.reply_text(
                f"⚠️ {user_name} kullanıcısı bulunamadı veya grupta yönetici değil.\n\n"
                f"💡 Alternatif yöntemler:\n"
                f"• Kullanıcının mesajına reply atarak /resetwarn\n"
                f"• /resetwarn 123456789 (user_id ile)"
            )
        else:
            await update.message.reply_text(
                "❓ Kullanım:\n"
                "• Mesaja reply atarak /resetwarn\n"
                "• /resetwarn @kullaniciadi\n"
                "• /resetwarn 123456789 (user_id ile)"
            )
        return
    
    try:
        from db.database import reset_warnings, reset_mute_count, log_action
        reset_warnings(user_id)
        reset_mute_count(user_id)
        
        admin_name = update.effective_user.first_name or update.effective_user.username
        log_action(user_id, "reset", f"Sayaçlar sıfırlandı: {admin_name}")
        
        await update.message.reply_text(
            f"✅ {user_name} kullanıcısının tüm sayaçları sıfırlandı.\n"
            f"• Uyarılar: 0\n"
            f"• Susturmalar: 0"
        )
        logger.info(f"🔄 Reset başarılı | user_id={user_id} | admin={update.effective_user.id}")
        
    except Exception as e:
        logger.error(f"❌ Reset hatası: {e}")
        await update.message.reply_text(f"❌ Sıfırlama başarısız: {e}")


@register_command("stats", admin_only=True)
async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Kullanıcının istatistiklerini gösterir.
    Kullanım: /stats user_id veya mesaja reply
    """
    logger.info(f"📨 /stats komutu alındı | from={update.effective_user.id}")
    
    if not await is_admin(update, context):
        await update.message.reply_text(
            "⛔ Bu komutu kullanma yetkiniz yok.\n\n"
            "📌 Gereksinimler:\n"
            "• Grup yöneticisi veya kurucu olmalısınız\n\n"
            "💡 Grup sahibinden bu yetkileri isteyebilirsiniz."
        )
        return
    
    user_id, user_name = await get_target_user_id(update, context)
    
    if user_id is None:
        if user_name and user_name.startswith("@"):
            await update.message.reply_text(
                f"⚠️ {user_name} kullanıcısı bulunamadı veya grupta yönetici değil.\n\n"
                f"💡 Alternatif yöntemler:\n"
                f"• Kullanıcının mesajına reply atarak /stats\n"
                f"• /stats 123456789 (user_id ile)"
            )
        else:
            await update.message.reply_text(
                "❓ Kullanım:\n"
                "• Mesaja reply atarak /stats\n"
                "• /stats @kullaniciadi\n"
                "• /stats 123456789 (user_id ile)"
            )
        return
    
    try:
        from db.database import get_user_stats, get_warning_count, get_mute_count
        from config.config import WARN_LIMIT, MUTE_LIMIT
        
        stats = get_user_stats(user_id)
        warn_count = get_warning_count(user_id)
        mute_count = get_mute_count(user_id)
        
        user_info = stats.get("user")
        username = user_info["username"] if user_info and user_info.get("username") else str(user_id)
        
        await update.message.reply_text(
            f"📊 Kullanıcı İstatistikleri\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"👤 Kullanıcı: {username}\n"
            f"🆔 ID: {user_id}\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"⚠️ Uyarı: {warn_count}/{WARN_LIMIT}\n"
            f"🔇 Susturma: {mute_count}/{MUTE_LIMIT}\n"
            f"📝 Toplam İhlal: {stats.get('violation_count', 0)}\n"
            f"📋 Toplam Aksiyon: {stats.get('action_count', 0)}"
        )
        logger.info(f"📊 Stats görüntülendi | user_id={user_id} | admin={update.effective_user.id}")
        
    except Exception as e:
        logger.error(f"❌ Stats hatası: {e}")
        await update.message.reply_text(f"❌ İstatistikler alınamadı: {e}")


@register_command("mute", admin_only=True)
async def mute_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Kullanıcıyı manuel olarak susturur.
    Kullanım: /mute [süre_dakika] - mesaja reply ile
             /mute user_id [süre_dakika]
    """
    logger.info(f"📨 /mute komutu alındı | from={update.effective_user.id}")
    
    if not await is_admin(update, context):
        await update.message.reply_text("⛔ Bu komutu sadece yöneticiler kullanabilir.")
        return
    
    user_id, user_name = await get_target_user_id(update, context)
    
    # Süreyi belirle
    duration = 10  # varsayılan dakika
    if context.args:
        for arg in context.args:
            try:
                duration = int(arg)
                break
            except ValueError:
                continue
    
    if user_id is None:
        if user_name and user_name.startswith("@"):
            await update.message.reply_text(
                f"⚠️ {user_name} kullanıcısı bulunamadı veya grupta yönetici değil.\n\n"
                f"💡 Alternatif yöntemler:\n"
                f"• Kullanıcının mesajına reply atarak /mute\n"
                f"• /mute 123456789 [süre]"
            )
        else:
            await update.message.reply_text(
                "❓ Kullanım:\n"
                "• Mesaja reply atarak /mute [süre]\n"
                "• /mute @kullaniciadi [süre]\n"
                "• /mute 123456789 [süre]\n\n"
                "Süre belirtilmezse 10 dakika uygulanır."
            )
        return
    
    # Hedef kullanıcı kısıtlanabilir mi kontrol et
    can_restrict, error_msg = await check_target_restrictions(update, context, user_id, user_name)
    if not can_restrict:
        await update.message.reply_text(error_msg)
        return
    
    chat_id = update.effective_chat.id
    
    try:
        permissions = ChatPermissions(
            can_send_messages=False,
            can_send_audios=False,
            can_send_documents=False,
            can_send_photos=False,
            can_send_videos=False,
            can_send_video_notes=False,
            can_send_voice_notes=False,
            can_send_polls=False,
            can_send_other_messages=False,
            can_add_web_page_previews=False,
        )
        
        until_date = datetime.utcnow() + timedelta(minutes=duration)
        await context.bot.restrict_chat_member(chat_id, user_id, permissions=permissions, until_date=until_date)
        
        from db.database import log_action
        admin_name = update.effective_user.first_name or update.effective_user.username
        log_action(user_id, "mute", f"Manuel susturma ({duration} dk) - Yönetici: {admin_name}")
        
        await update.message.reply_text(f"🔇 {user_name} {duration} dakika susturuldu.")
        logger.info(f"🔇 Manuel mute başarılı | user_id={user_id} | duration={duration} | admin={update.effective_user.id}")
        
    except Exception as e:
        error_msg = str(e).lower()
        logger.error(f"❌ Mute hatası: {e}")
        
        if "not enough rights" in error_msg or "admin" in error_msg or "yetkili" in error_msg:
            await update.message.reply_text(
                "❌ Susturma başarısız!\n\n"
                "🤖 Botun 'Üyeleri kısıtlama' yetkisi yok.\n"
                "💡 Lütfen bota yönetici yetkisi verin."
            )
        elif "user is an administrator" in error_msg:
            await update.message.reply_text(
                "❌ Susturma başarısız!\n\n"
                "👑 Bu kullanıcı bir yönetici.\n"
                "Yöneticiler susturulamaz."
            )
        else:
            await update.message.reply_text(f"❌ Susturma başarısız: {e}")


@register_command("ban", admin_only=True)
async def ban_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Kullanıcıyı gruptan yasaklar.
    Kullanım: /ban user_id veya mesaja reply
    """
    logger.info(f"📨 /ban komutu alındı | from={update.effective_user.id}")
    
    if not await is_admin(update, context):
        await update.message.reply_text("⛔ Bu komutu sadece yöneticiler kullanabilir.")
        return
    
    user_id, user_name = await get_target_user_id(update, context)
    
    if user_id is None:
        if user_name and user_name.startswith("@"):
            await update.message.reply_text(
                f"⚠️ {user_name} kullanıcısı bulunamadı veya grupta yönetici değil.\n\n"
                f"💡 Alternatif yöntemler:\n"
                f"• Kullanıcının mesajına reply atarak /ban\n"
                f"• /ban 123456789 (user_id ile)"
            )
        else:
            await update.message.reply_text(
                "❓ Kullanım:\n"
                "• Mesaja reply atarak /ban\n"
                "• /ban @kullaniciadi\n"
                "• /ban 123456789 (user_id ile)"
            )
        return
    
    # Hedef kullanıcı kısıtlanabilir mi kontrol et
    can_restrict, error_msg = await check_target_restrictions(update, context, user_id, user_name)
    if not can_restrict:
        await update.message.reply_text(error_msg)
        return
    
    chat_id = update.effective_chat.id
    
    try:
        await context.bot.ban_chat_member(chat_id, user_id)
        
        from db.database import log_action
        admin_name = update.effective_user.first_name or update.effective_user.username
        log_action(user_id, "ban", f"Manuel ban - Yönetici: {admin_name}")
        
        await update.message.reply_text(f"🚫 {user_name} gruptan yasaklandı.")
        logger.info(f"🚫 Manuel ban başarılı | user_id={user_id} | admin={update.effective_user.id}")
        
    except Exception as e:
        error_msg = str(e).lower()
        logger.error(f"❌ Ban hatası: {e}")
        
        if "not enough rights" in error_msg or "admin" in error_msg or "yetkili" in error_msg:
            await update.message.reply_text(
                "❌ Ban kaldırılamadı!\n\n"
                "🤖 Botun 'Üyeleri kısıtlama' yetkisi yok.\n"
                "💡 Lütfen bota yönetici yetkisi verin."
            )
        elif "user is an administrator" in error_msg:
            await update.message.reply_text(
                "❌ Banlama başarısız!\n\n"
                "👑 Bu kullanıcı bir yönetici.\n"
                "Yöneticiler banlanamaz."
            )
        else:
            await update.message.reply_text(f"❌ Banlama başarısız: {e}")


@register_command("komutlar", admin_only=False)
async def commands_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tüm kullanılabilir komutları listeler."""
    logger.info(f"📨 /komutlar komutu alındı | from={update.effective_user.id}")
    
    admin = await is_admin(update, context)
    
    commands_text = "📋 Kullanılabilir Komutlar\n━━━━━━━━━━━━━━━━━━━━━\n\n"
    
    if admin:
        commands_text += "👑 Yönetici Komutları:\n"
        commands_text += "• /mute [süre] - Kullanıcıyı sustur\n"
        commands_text += "• /unmute - Susturmayı kaldır\n"
        commands_text += "• /ban - Kullanıcıyı yasakla\n"
        commands_text += "• /unban - Yasağı kaldır\n"
        commands_text += "• /kick - Kullanıcıyı at\n"
        commands_text += "• /resetwarn - Uyarıları sıfırla\n"
        commands_text += "• /stats - Kullanıcı istatistikleri\n"
        commands_text += "• /pin - Mesajı sabitle\n"
        commands_text += "• /unpin - Sabitlemeyi kaldır\n\n"
        commands_text += "💡 İpucu: Komutları mesaja reply atarak\n"
        commands_text += "veya user_id ile kullanabilirsiniz.\n\n"
    
    commands_text += "📌 Genel Komutlar:\n"
    commands_text += "• /start - Botu başlat\n"
    commands_text += "• /help - Yardım\n"
    commands_text += "• /id - ID bilgilerini göster\n"
    commands_text += "• /info - Kullanıcı bilgileri\n"
    commands_text += "• /komutlar - Bu liste"
    
    await update.message.reply_text(commands_text)


# ════════════════════════════════════════════════════════════════════════════════
# 🆕 YENİ KOMUT EKLEME ALANI
# ════════════════════════════════════════════════════════════════════════════════
#
# Yeni komut eklemek için aşağıdaki şablonu kullanın:
#
# ┌─────────────────────────────────────────────────────────────────────────────┐
# │ ŞABLON - Yönetici Komutu (mute, ban, kick gibi)                             │
# ├─────────────────────────────────────────────────────────────────────────────┤
# │                                                                             │
# │ @register_command("komut_adi", admin_only=True)                             │
# │ async def komut_adi_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
# │     """Komut açıklaması."""                                                 │
# │                                                                             │
# │     # Yetki kontrolü (mute/ban için check_restrict_permission=True)         │
# │     if not await is_admin(update, context, check_restrict_permission=True): │
# │         await update.message.reply_text("⛔ Yetkiniz yok.")                 │
# │         return                                                              │
# │                                                                             │
# │     # Hedef kullanıcıyı al                                                  │
# │     user_id, user_name = await get_target_user_id(update, context)          │
# │     if user_id is None:                                                     │
# │         await update.message.reply_text("❓ Kullanım: /komut_adi user_id")  │
# │         return                                                              │
# │                                                                             │
# │     # İşlemi yap                                                            │
# │     chat_id = update.effective_chat.id                                      │
# │     # ... kodunuz ...                                                       │
# │                                                                             │
# └─────────────────────────────────────────────────────────────────────────────┘
#
# ┌─────────────────────────────────────────────────────────────────────────────┐
# │ ŞABLON - Genel Komut (herkes kullanabilir)                                  │
# ├─────────────────────────────────────────────────────────────────────────────┤
# │                                                                             │
# │ @register_command("komut_adi", admin_only=False)                            │
# │ async def komut_adi_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
# │     """Komut açıklaması."""                                                 │
# │     await update.message.reply_text("Merhaba!")                             │
# │                                                                             │
# └─────────────────────────────────────────────────────────────────────────────┘
#
# 💡 Kullanılabilir Yardımcı Fonksiyonlar:
#    - is_admin(update, context)                    → Yönetici mi kontrol eder
#    - is_admin(update, context, check_restrict_permission=True) → Kısıtlama yetkisi var mı
#    - get_target_user_id(update, context)          → Reply veya argümandan user_id alır
#    - context.bot.restrict_chat_member(...)        → Kullanıcıyı kısıtla/sustur
#    - context.bot.ban_chat_member(...)             → Kullanıcıyı banla
#    - context.bot.unban_chat_member(...)           → Banı kaldır
#
# 📝 NOT: Komut ekledikten sonra botu yeniden başlatın!
#
# ════════════════════════════════════════════════════════════════════════════════

# 👇 YENİ KOMUTLARINIZI BURAYA EKLEYİN 👇


# ─────────────────────────────────────────────────────────────────────────────
# ÖRNEK: /kick komutu - Kullanıcıyı gruptan atar (tekrar katılabilir)
# ─────────────────────────────────────────────────────────────────────────────
@register_command("kick", admin_only=True)
async def kick_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Kullanıcıyı gruptan atar (tekrar katılabilir)."""
    logger.info(f"📨 /kick komutu alındı | from={update.effective_user.id}")
    
    if not await is_admin(update, context):
        await update.message.reply_text("⛔ Bu komutu sadece yöneticiler kullanabilir.")
        return
    
    user_id, user_name = await get_target_user_id(update, context)
    
    if user_id is None:
        if user_name and user_name.startswith("@"):
            await update.message.reply_text(
                f"⚠️ {user_name} kullanıcısı bulunamadı veya grupta yönetici değil.\n\n"
                f"💡 Alternatif yöntemler:\n"
                f"• Kullanıcının mesajına reply atarak /kick\n"
                f"• /kick 123456789 (user_id ile)"
            )
        else:
            await update.message.reply_text(
                "❓ Kullanım:\n"
                "• Mesaja reply atarak /kick\n"
                "• /kick @kullaniciadi\n"
                "• /kick 123456789 (user_id ile)"
            )
        return
    
    # Hedef kullanıcı kısıtlanabilir mi kontrol et
    can_restrict, error_msg = await check_target_restrictions(update, context, user_id, user_name)
    if not can_restrict:
        await update.message.reply_text(error_msg)
        return
    
    chat_id = update.effective_chat.id
    
    try:
        # Önce banla, sonra banı kaldır (kick etkisi)
        await context.bot.ban_chat_member(chat_id, user_id)
        await context.bot.unban_chat_member(chat_id, user_id)
        
        from db.database import log_action
        admin_name = update.effective_user.first_name or update.effective_user.username
        log_action(user_id, "kick", f"Gruptan atıldı - Yönetici: {admin_name}")
        
        await update.message.reply_text(f"👢 {user_name} gruptan atıldı.\n💡 Tekrar katılabilir.")
        logger.info(f"👢 Kick başarılı | user_id={user_id} | admin={update.effective_user.id}")
        
    except Exception as e:
        error_msg = str(e).lower()
        logger.error(f"❌ Kick hatası: {e}")
        
        if "can't remove chat owner" in error_msg or "chat owner" in error_msg:
            await update.message.reply_text(
                f"❌ {user_name} grup sahibi!\n\n"
                "👑 Grup sahibi atılamaz."
            )
        elif "not enough rights" in error_msg or "admin" in error_msg:
            await update.message.reply_text(
                "❌ Kullanıcı atılamadı!\n\n"
                "🤖 Botun 'Üyeleri kısıtlama' yetkisi yok."
            )
        elif "user is an administrator" in error_msg:
            await update.message.reply_text(
                "❌ Kullanıcı atılamadı!\n\n"
                "👑 Bu kullanıcı bir yönetici."
            )
        else:
            await update.message.reply_text(f"❌ Kick başarısız: {e}")


# ─────────────────────────────────────────────────────────────────────────────
# ÖRNEK: /pin komutu - Mesajı sabitle
# ─────────────────────────────────────────────────────────────────────────────
@register_command("pin", admin_only=True)
async def pin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Yanıtlanan mesajı sabitleler."""
    logger.info(f"📨 /pin komutu alındı | from={update.effective_user.id}")
    
    if not await is_admin(update, context):
        await update.message.reply_text("⛔ Bu komutu sadece yöneticiler kullanabilir.")
        return
    
    if not update.message.reply_to_message:
        await update.message.reply_text(
            "❓ Kullanım:\n"
            "Sabitlemek istediğiniz mesaja reply atarak /pin yazın."
        )
        return
    
    try:
        await context.bot.pin_chat_message(
            chat_id=update.effective_chat.id,
            message_id=update.message.reply_to_message.message_id,
            disable_notification=False
        )
        await update.message.reply_text("📌 Mesaj sabitlendi!")
        logger.info(f"📌 Mesaj sabitlendi | admin={update.effective_user.id}")
        
    except Exception as e:
        logger.error(f"❌ Pin hatası: {e}")
        await update.message.reply_text(f"❌ Mesaj sabitlenemedi: {e}")


# ─────────────────────────────────────────────────────────────────────────────
# ÖRNEK: /unpin komutu - Sabitlenmiş mesajı kaldır
# ─────────────────────────────────────────────────────────────────────────────
@register_command("unpin", admin_only=True)
async def unpin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Sabitlenmiş mesajı kaldırır."""
    logger.info(f"📨 /unpin komutu alındı | from={update.effective_user.id}")
    
    if not await is_admin(update, context):
        await update.message.reply_text("⛔ Bu komutu sadece yöneticiler kullanabilir.")
        return
    
    try:
        await context.bot.unpin_all_chat_messages(chat_id=update.effective_chat.id)
        await update.message.reply_text("📌 Tüm sabitlenmiş mesajlar kaldırıldı!")
        logger.info(f"📌 Sabitleme kaldırıldı | admin={update.effective_user.id}")
        
    except Exception as e:
        logger.error(f"❌ Unpin hatası: {e}")
        await update.message.reply_text(f"❌ Sabitleme kaldırılamadı: {e}")


# ─────────────────────────────────────────────────────────────────────────────
# ÖRNEK: /id komutu - Kullanıcı ID'sini gösterir
# ─────────────────────────────────────────────────────────────────────────────
@register_command("id", admin_only=False)
async def id_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Kullanıcı ve grup ID'sini gösterir."""
    user = update.effective_user
    chat = update.effective_chat
    
    text = f"👤 Kullanıcı ID: `{user.id}`\n"
    
    if update.message.reply_to_message:
        target = update.message.reply_to_message.from_user
        text += f"↩️ Yanıtlanan: `{target.id}`\n"
    
    if chat.type != "private":
        text += f"💬 Grup ID: `{chat.id}`"
    
    await update.message.reply_text(text, parse_mode="Markdown")


# ─────────────────────────────────────────────────────────────────────────────
# ÖRNEK: /info komutu - Kullanıcı bilgilerini gösterir
# ─────────────────────────────────────────────────────────────────────────────
@register_command("info", admin_only=False)
async def info_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Kullanıcı bilgilerini gösterir."""
    
    # Reply varsa o kullanıcının bilgisini göster
    if update.message.reply_to_message:
        user = update.message.reply_to_message.from_user
    else:
        user = update.effective_user
    
    info_text = f"👤 Kullanıcı Bilgileri\n"
    info_text += f"━━━━━━━━━━━━━━━━━━━━━\n"
    info_text += f"🆔 ID: `{user.id}`\n"
    info_text += f"📛 Ad: {user.first_name or '-'}\n"
    info_text += f"📛 Soyad: {user.last_name or '-'}\n"
    info_text += f"👤 Username: @{user.username}\n" if user.username else ""
    info_text += f"🤖 Bot: {'Evet' if user.is_bot else 'Hayır'}"
    
    await update.message.reply_text(info_text, parse_mode="Markdown")


# ═══════════════════════════════════════════════════════════════════════════════
# 👆 YUKARIDAKİ ÖRNEKLERİ REFERANS ALARAK KENDİ KOMUTLARINIZI EKLEYEBİLİRSİNİZ 👆
# ═══════════════════════════════════════════════════════════════════════════════