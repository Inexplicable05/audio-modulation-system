"""
Audio Modulation Package
Professional 256-FSK Data-over-Audio System
"""

from .encoder import AudioEncoder
from .decoder import AudioDecoder
from .config import config

__version__ = "1.0.0"
__all__ = ['AudioEncoder', 'AudioDecoder', 'config']
