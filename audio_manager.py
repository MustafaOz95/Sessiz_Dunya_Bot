from typing import Dict, Optional
from datetime import datetime

class AudioManager:
    def __init__(self):
        self.audio_files: Dict[str, dict] = {}
    
    def add_audio(self, file_id: str, file_name: str, file_size: int) -> None:
        """Add a voice message to memory storage."""
        self.audio_files[file_id] = {
            "name": file_name,
            "size": file_size,
            "status": "pending",
            "downloaded_at": None,
            "created_at": datetime.now()
        }
    
    def update_status(self, file_id: str, status: str) -> None:
        """Update download status of an audio file."""
        if file_id in self.audio_files:
            self.audio_files[file_id]["status"] = status
            if status == "completed":
                self.audio_files[file_id]["downloaded_at"] = datetime.now()
    
    def get_audio(self, file_id: str) -> Optional[dict]:
        """Retrieve audio file info from memory."""
        return self.audio_files.get(file_id)
    
    def get_all_audio(self) -> Dict[str, dict]:
        """Get all stored audio files."""
        return self.audio_files
    
    def remove_audio(self, file_id: str) -> bool:
        """Remove audio file from memory storage."""
        if file_id in self.audio_files:
            del self.audio_files[file_id]
            return True
        return False
    
    def get_active_downloads(self) -> Dict[str, dict]:
        """Get currently downloading audio files."""
        return {fid: info for fid, info in self.audio_files.items() 
                if info["status"] == "downloading"}

# Global instance
audio_manager = AudioManager()
