"""
Phase 2: Signal Detector
Detects if audio contains encoded FSK signal
"""

import numpy as np
from typing import Tuple, Dict
import logging

logger = logging.getLogger(__name__)


class SignalDetector:
    """Detects presence of FSK-encoded signal in audio."""
    
    def __init__(self, sample_rate: int = 44100, 
                 base_freq: int = 1000, 
                 freq_step: int = 30):
        self.sample_rate = sample_rate
        self.base_freq = base_freq
        self.freq_step = freq_step
        
        # Calculate expected frequency range
        self.min_freq = base_freq
        self.max_freq = base_freq + (255 * freq_step)  # 8650 Hz
        
        logger.info(f"Signal detector initialized: {self.min_freq}-{self.max_freq} Hz")
    
    def analyze_spectrum(self, audio: np.ndarray) -> Dict:
        """
        Analyze frequency spectrum of audio.
        
        Args:
            audio: Audio samples
            
        Returns:
            Dict with spectrum analysis results
        """
        # Apply window
        window = np.hanning(len(audio))
        windowed = audio * window
        
        # FFT
        fft = np.fft.rfft(windowed)
        freqs = np.fft.rfftfreq(len(audio), 1/self.sample_rate)
        magnitudes = np.abs(fft)
        
        # Find peaks
        peak_idx = np.argmax(magnitudes)
        peak_freq = freqs[peak_idx]
        peak_magnitude = magnitudes[peak_idx]
        
        # Get frequencies in our range
        in_range_mask = (freqs >= self.min_freq) & (freqs <= self.max_freq)
        in_range_energy = np.sum(magnitudes[in_range_mask])
        total_energy = np.sum(magnitudes)
        
        # Get top 5 frequencies
        top_indices = np.argsort(magnitudes)[-5:][::-1]
        top_freqs = [(freqs[i], magnitudes[i]) for i in top_indices]
        
        return {
            'peak_freq': float(peak_freq),
            'peak_magnitude': float(peak_magnitude),
            'in_range_energy': float(in_range_energy),
            'total_energy': float(total_energy),
            'in_range_ratio': float(in_range_energy / total_energy) if total_energy > 0 else 0.0,
            'top_frequencies': [(float(f), float(m)) for f, m in top_freqs],
            'frequencies': freqs,
            'magnitudes': magnitudes
        }
    
    def is_encoded_signal(self, audio: np.ndarray, 
                         threshold: float = 0.3) -> Tuple[bool, Dict]:
        """
        Determine if audio contains encoded FSK signal.
        
        Args:
            audio: Audio samples
            threshold: Minimum ratio of energy in our frequency range
            
        Returns:
            (is_encoded, analysis_dict)
        """
        analysis = self.analyze_spectrum(audio)
        
        # Check if significant energy is in our frequency range
        is_encoded = analysis['in_range_ratio'] > threshold
        
        # Additional check: peak should be in range
        peak_in_range = (self.min_freq <= analysis['peak_freq'] <= self.max_freq)
        
        # Final decision
        is_signal = is_encoded and peak_in_range
        
        analysis['is_signal'] = is_signal
        analysis['peak_in_range'] = peak_in_range
        
        if is_signal:
            logger.debug(f"Encoded signal detected: peak={analysis['peak_freq']:.1f}Hz, "
                        f"ratio={analysis['in_range_ratio']:.2%}")
        
        return is_signal, analysis
    
    def detect_frequencies(self, audio: np.ndarray, 
                          min_magnitude: float = 50.0) -> list:
        """
        Detect all significant frequencies in our range.
        
        Args:
            audio: Audio samples
            min_magnitude: Minimum magnitude to consider
            
        Returns:
            List of (frequency, magnitude) tuples
        """
        analysis = self.analyze_spectrum(audio)
        
        # Filter frequencies in our range with sufficient magnitude
        detected = []
        for freq, mag in zip(analysis['frequencies'], analysis['magnitudes']):
            if (self.min_freq <= freq <= self.max_freq) and (mag >= min_magnitude):
                detected.append((float(freq), float(mag)))
        
        # Sort by magnitude
        detected.sort(key=lambda x: x[1], reverse=True)
        
        return detected[:10]  # Top 10
    
    def get_signal_strength(self, audio: np.ndarray) -> float:
        """
        Get overall signal strength (0.0 to 1.0).
        
        Args:
            audio: Audio samples
            
        Returns:
            Normalized signal strength
        """
        rms = np.sqrt(np.mean(audio**2))
        # Normalize to 0-1 range (assuming max amplitude is 1.0)
        return float(min(rms * 5, 1.0))  # Scale up for better visibility
