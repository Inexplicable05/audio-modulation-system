"""
DSP Utilities Module
Signal processing functions: FFT, windowing, tone generation, frequency detection
"""

import numpy as np
from scipy import signal
from typing import Tuple, Optional
import logging

logger = logging.getLogger(__name__)


def generate_tone(frequency: float, duration: float, sample_rate: int, 
                  amplitude: float = 0.5, window: Optional[str] = None) -> np.ndarray:
    """
    Generate a pure sine wave tone.
    
    Args:
        frequency: Tone frequency in Hz
        duration: Duration in seconds
        sample_rate: Sample rate in Hz
        amplitude: Amplitude (0.0 to 1.0)
        window: Window function name ('hann', 'hamming', etc.) or None
        
    Returns:
        1D numpy array of audio samples
    """
    num_samples = int(duration * sample_rate)
    t = np.linspace(0, duration, num_samples, endpoint=False)
    
    # Generate sine wave
    tone = amplitude * np.sin(2 * np.pi * frequency * t)
    
    # Apply window if requested
    if window:
        window_func = get_window(window, num_samples)
        tone *= window_func
    
    return tone


def get_window(window_type: str, size: int) -> np.ndarray:
    """Get window function array."""
    if window_type == 'hann':
        return signal.windows.hann(size)
    elif window_type == 'hamming':
        return signal.windows.hamming(size)
    elif window_type == 'blackman':
        return signal.windows.blackman(size)
    else:
        return np.ones(size)


def byte_to_frequency(byte_value: int, base_freq: float, freq_step: float) -> float:
    """Convert byte value (0-255) to corresponding frequency."""
    if not 0 <= byte_value <= 255:
        raise ValueError(f"Byte value must be 0-255, got {byte_value}")
    
    return base_freq + (byte_value * freq_step)


def frequency_to_byte(frequency: float, base_freq: float, freq_step: float) -> int:
    """Convert frequency back to byte value (0-255)."""
    byte_value = round((frequency - base_freq) / freq_step)
    
    # Clamp to valid range
    return max(0, min(255, byte_value))


def detect_peak_frequency(audio_segment: np.ndarray, sample_rate: int,
                         min_freq: float = 500, max_freq: float = 8000,
                         window_type: str = 'hann') -> Tuple[float, float]:
    """
    Detect the dominant frequency in an audio segment using FFT.
    
    Args:
        audio_segment: Audio samples
        sample_rate: Sample rate in Hz
        min_freq: Minimum frequency to search (Hz)
        max_freq: Maximum frequency to search (Hz)
        window_type: Window function to apply
        
    Returns:
        (peak_frequency, magnitude)
    """
    # Apply window to reduce spectral leakage
    windowed = audio_segment * get_window(window_type, len(audio_segment))
    
    # Compute FFT
    fft_result = np.fft.rfft(windowed)
    fft_freqs = np.fft.rfftfreq(len(audio_segment), 1/sample_rate)
    fft_magnitude = np.abs(fft_result)
    
    # Limit search to specified frequency range
    freq_mask = (fft_freqs >= min_freq) & (fft_freqs <= max_freq)
    
    if not np.any(freq_mask):
        logger.warning(f"No frequencies in range {min_freq}-{max_freq} Hz")
        return 0.0, 0.0
    
    # Find peak
    masked_magnitude = fft_magnitude[freq_mask]
    masked_freqs = fft_freqs[freq_mask]
    
    peak_idx = np.argmax(masked_magnitude)
    peak_freq = masked_freqs[peak_idx]
    peak_mag = masked_magnitude[peak_idx]
    
    return float(peak_freq), float(peak_mag)


def detect_signal_strength(audio_segment: np.ndarray) -> float:
    """
    Calculate RMS (root mean square) signal strength.
    Returns value between 0.0 and 1.0
    """
    if len(audio_segment) == 0:
        return 0.0
    
    rms = np.sqrt(np.mean(audio_segment ** 2))
    return float(rms)


def apply_fade(audio: np.ndarray, fade_in_samples: int = 100, 
               fade_out_samples: int = 100) -> np.ndarray:
    """Apply smooth fade in/out to avoid clicks."""
    result = audio.copy()
    
    # Fade in
    if fade_in_samples > 0 and len(audio) > fade_in_samples:
        fade_curve = np.linspace(0, 1, fade_in_samples)
        result[:fade_in_samples] *= fade_curve
    
    # Fade out
    if fade_out_samples > 0 and len(audio) > fade_out_samples:
        fade_curve = np.linspace(1, 0, fade_out_samples)
        result[-fade_out_samples:] *= fade_curve
    
    return result


def normalize_audio(audio: np.ndarray, target_peak: float = 0.9) -> np.ndarray:
    """Normalize audio to target peak amplitude."""
    current_peak = np.max(np.abs(audio))
    
    if current_peak == 0:
        return audio
    
    scale = target_peak / current_peak
    return audio * scale


def create_symbol_with_overlap(frequency: float, duration: float, 
                               sample_rate: int, overlap_factor: float = 0.25) -> np.ndarray:
    """
    Create a tone symbol with smooth overlap regions.
    
    Args:
        frequency: Tone frequency
        duration: Symbol duration
        sample_rate: Sample rate
        overlap_factor: Fraction of symbol to use for fade (0.0-0.5)
        
    Returns:
        Audio samples for symbol
    """
    num_samples = int(duration * sample_rate)
    overlap_samples = int(num_samples * overlap_factor)
    
    # Generate tone
    tone = generate_tone(frequency, duration, sample_rate, amplitude=0.7)
    
    # Apply fade
    tone = apply_fade(tone, fade_in_samples=overlap_samples, 
                     fade_out_samples=overlap_samples)
    
    return tone


def calculate_snr(signal_audio: np.ndarray, noise_audio: np.ndarray) -> float:
    """
    Calculate Signal-to-Noise Ratio in dB.
    
    Args:
        signal_audio: Audio with signal
        noise_audio: Audio with only noise
        
    Returns:
        SNR in decibels
    """
    signal_power = np.mean(signal_audio ** 2)
    noise_power = np.mean(noise_audio ** 2)
    
    if noise_power == 0:
        return float('inf')
    
    snr = 10 * np.log10(signal_power / noise_power)
    return float(snr)
