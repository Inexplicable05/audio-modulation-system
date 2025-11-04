"""
Configuration Module
Loads and validates configuration from config.yaml
"""

import yaml
import os
from pathlib import Path
from typing import Any, Dict

# Default configuration (fallback if config.yaml missing)
DEFAULT_CONFIG = {
    'signal': {
        'sample_rate': 44100,
        'base_frequency': 1000,
        'frequency_step': 30,
        'symbol_duration': 0.060,
    },
    'preamble': {
        'duration': 0.5,
        'frequency': 440,
        'repetitions': 3,
    },
    'framing': {
        'frame_size': 256,
        'enable_crc': True,
    },
    'quality': {
        'window_type': 'hann',
        'overlap_factor': 0.25,
    },
    'live_decode': {
        'chunk_duration': 0.1,
        'noise_threshold': 0.01,
        'auto_stop_silence': 2.0,
    },
    'files': {
        'default_output_dir': 'output',
        'compression': True,
        'add_metadata': True,
    },
    'logging': {
        'level': 'INFO',
        'save_to_file': True,
        'log_dir': 'logs',
    },
    'visualization': {
        'show_spectrogram': False,
        'show_live_fft': True,
        'plot_width': 80,
    }
}


class Config:
    """Configuration singleton."""
    
    _instance = None
    _config: Dict[str, Any] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._load_config()
        return cls._instance
    
    def _load_config(self):
        """Load configuration from file or use defaults."""
        # Find config.yaml in project root
        config_path = Path(__file__).parent.parent / 'config.yaml'
        
        if config_path.exists():
            try:
                with open(config_path, 'r') as f:
                    self._config = yaml.safe_load(f)
                print(f"[OK] Loaded configuration from {config_path}")
            except Exception as e:
                print(f"[WARNING] Error loading config.yaml: {e}")
                print("  Using default configuration")
                self._config = DEFAULT_CONFIG
        else:
            print(f"[WARNING] config.yaml not found at {config_path}")
            print("  Using default configuration")
            self._config = DEFAULT_CONFIG
    
    def get(self, *keys, default=None):
        """Get nested config value. Usage: config.get('signal', 'sample_rate')"""
        value = self._config
        for key in keys:
            if isinstance(value, dict):
                value = value.get(key)
            else:
                return default
            if value is None:
                return default
        return value
    
    def __getitem__(self, key):
        """Allow dict-like access."""
        return self._config[key]
    
    def __contains__(self, key):
        """Allow 'in' operator."""
        return key in self._config


# Singleton instance
config = Config()
