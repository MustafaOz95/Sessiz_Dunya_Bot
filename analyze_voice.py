from speech.speech_to_text import speech_to_text
from content_filter import contains_banned_words
from moderation.moderation import handle_violation
from logs.logger import log_event

async def analyze_voice(update, context, file_path):
    user_id = update.message.from_user.id

    text = speech_to_text(file_path)

    if contains_banned_words(text):
        log_event(user_id, text, "VIOLATION")
        await handle_violation(update, context)
    else:
        log_event(user_id, text, "CLEAN")
