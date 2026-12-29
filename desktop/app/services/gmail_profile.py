"""
Gmail Profile Picture Fetcher
Fetches user profile picture from Gmail using email address
"""

from PyQt6.QtCore import QObject, pyqtSignal, QThread
from PyQt6.QtGui import QPixmap, QImage
from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkRequest
from PyQt6.QtCore import QUrl, QByteArray
import hashlib
import requests
from typing import Optional


class GmailProfileFetcher(QObject):
    """Fetches Gmail profile picture using Gravatar"""
    
    profile_loaded = pyqtSignal(QPixmap)
    profile_failed = pyqtSignal(str)
    
    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.network_manager = QNetworkAccessManager()
    
    def fetch_profile(self, email: str, size: int = 64):
        """Fetch profile picture for email using Gravatar"""
        try:
            # Generate Gravatar URL
            gravatar_url = self._generate_gravatar_url(email, size)
            
            # Create network request
            url = QUrl(gravatar_url)
            request = QNetworkRequest(url)
            
            # Fetch image
            reply = self.network_manager.get(request)
            reply.finished.connect(lambda: self._on_profile_loaded(reply))
            
        except Exception as e:
            self.profile_failed.emit(f"Failed to fetch profile: {str(e)}")
    
    def _generate_gravatar_url(self, email: str, size: int) -> str:
        """Generate Gravatar URL from email"""
        # Normalize email
        email = email.strip().lower()
        
        # Create MD5 hash
        email_hash = hashlib.md5(email.encode()).hexdigest()
        
        # Generate URL
        return f"https://www.gravatar.com/avatar/{email_hash}?s={size}&d=identicon"
    
    def _on_profile_loaded(self, reply):
        """Handle profile picture loaded"""
        try:
            data = reply.readAll()
            pixmap = QPixmap()
            pixmap.loadFromData(data)
            
            if not pixmap.isNull():
                self.profile_loaded.emit(pixmap)
            else:
                self.profile_failed.emit("Failed to load profile image")
            
            reply.deleteLater()
        except Exception as e:
            self.profile_failed.emit(f"Error loading profile: {str(e)}")
            reply.deleteLater()


class FallbackProfileGenerator:
    """Generate fallback profile avatars when Gravatar fails"""
    
    @staticmethod
    def generate_avatar(email: str, size: int = 64, color: str = "#E65100") -> QPixmap:
        """Generate a simple avatar with first letter"""
        from PyQt6.QtGui import QPainter, QColor, QFont
        from PyQt6.QtCore import Qt
        
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # Draw circle background
        painter.setBrush(QColor(color))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(0, 0, size, size)
        
        # Draw first letter
        first_letter = email[0].upper() if email else 'U'
        painter.setPen(QColor("#FFFFFF"))
        painter.setFont(QFont("Arial", int(size * 0.4), QFont.Weight.Bold))
        painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, first_letter)
        
        painter.end()
        
        return pixmap
    
    @staticmethod
    def generate_default_avatar(size: int = 64) -> QPixmap:
        """Generate default avatar for unauthenticated users"""
        from PyQt6.QtGui import QPainter, QColor, QFont
        from PyQt6.QtCore import Qt
        
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # Draw gray circle
        painter.setBrush(QColor("#E0E0E0"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(0, 0, size, size)
        
        # Draw question mark
        painter.setPen(QColor("#757575"))
        painter.setFont(QFont("Arial", int(size * 0.4), QFont.Weight.Bold))
        painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "?")
        
        painter.end()
        
        return pixmap
