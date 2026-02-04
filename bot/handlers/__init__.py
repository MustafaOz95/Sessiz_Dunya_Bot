"""
Handlers paketi.
"""

from .handlers import handle_message, process_voice_message
from .voice_handler import handle_voice_or_audio

__all__ = ["handle_message", "process_voice_message", "handle_voice_or_audio"]