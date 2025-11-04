"""
Pilot Tone Module - Frequency Drift Correction
Continuous reference tone to detect and compensate for frequency shifts
"""

import numpy as np
from scipy import signal as scipy_signal
import logging

logger = logging.getLogger(__name__)


class PilotTone:
    """
    Pilot tone for frequency drift detection and correction.
    
    A pilot tone is a continuous reference frequency sent alongside data.
    By measuring the received pilot frequency, we can detect:
    - Sample rate mismatches (44.1kHz vs 48kHz)
    - DAC/ADC clock drift
    - Audio processing effects (pitch shift, time stretch)
    
    Used in: FM radio, TV broadcasting, wireless systems
    """
    
    def __init__(self, pilot_freq=500, sample_rate=44100):
        """
        Initialize pilot tone system.
        
        Args:
            pilot_freq: Reference frequency (Hz), default 500Hz
                       (Below data range 1000-8650Hz, won't interfere)
            sample_rate: Audio sample rate
        """
        self.pilot_freq = pilot_freq
        self.sample_rate = sample_rate
        self.expected_freq = pilot_freq
        self.measured_freq = None
        self.drift_ratio = 1.0  # Frequency correction factor
        
        logger.info(f"Pilot tone initialized: {pilot_freq}Hz @ {sample_rate}Hz")
    
    def generate_pilot(self, duration_sec):
        """
        Generate pilot tone signal.
        
        Args:
            duration_sec: Duration in seconds
            
        Returns:
            Pilot tone audio samples (normalized to 0.1 amplitude)
        """
        num_samples = int(duration_sec * self.sample_rate)
        t = np.arange(num_samples) / self.sample_rate
        
        # Generate sine wave at pilot frequency
        # Low amplitude (0.1) so it doesn't interfere with data
        pilot = 0.1 * np.sin(2 * np.pi * self.pilot_freq * t)
        
        return pilot.astype(np.float32)
    
    def mix_pilot_with_data(self, data_audio):
        """
        Mix pilot tone into data audio signal.
        
        Args:
            data_audio: FSK-encoded data signal
            
        Returns:
            Combined signal (data + pilot tone)
        """
        # Generate pilot for same duration as data
        pilot = self.generate_pilot(len(data_audio) / self.sample_rate)
        
        # Mix: data (0.8) + pilot (0.1) = 0.9 total amplitude
        # Leaves headroom to prevent clipping
        combined = 0.8 * data_audio + pilot
        
        logger.debug(f"Mixed pilot tone: data_len={len(data_audio)}, pilot_amp=0.1")
        
        return combined
    
    def detect_pilot_frequency(self, audio, window_duration=0.5):
        """
        Detect actual pilot frequency from received audio.
        Measures frequency drift caused by player/codec.
        
        Args:
            audio: Received audio samples
            window_duration: Analysis window (seconds)
            
        Returns:
            Detected pilot frequency (Hz)
        """
        window_samples = int(window_duration * self.sample_rate)
        
        # Use middle portion to avoid edge effects
        if len(audio) < window_samples:
            logger.warning(f"Audio too short for pilot detection: {len(audio)} samples")
            return self.expected_freq
        
        start = (len(audio) - window_samples) // 2
        window = audio[start:start + window_samples]
        
        # FFT to find peak in pilot frequency range
        fft_result = np.fft.rfft(window * np.hanning(len(window)))
        freqs = np.fft.rfftfreq(len(window), 1/self.sample_rate)
        magnitude = np.abs(fft_result)
        
        # Search for peak near expected pilot frequency (±50Hz)
        search_min = max(0, self.expected_freq - 50)
        search_max = self.expected_freq + 50
        
        search_mask = (freqs >= search_min) & (freqs <= search_max)
        search_freqs = freqs[search_mask]
        search_mag = magnitude[search_mask]
        
        if len(search_mag) == 0:
            logger.warning("No pilot tone detected in expected range")
            return self.expected_freq
        
        # Find peak
        peak_idx = np.argmax(search_mag)
        detected_freq = search_freqs[peak_idx]
        peak_mag = search_mag[peak_idx]
        
        # Validate peak is significant (not noise)
        noise_floor = np.median(magnitude)
        snr = peak_mag / noise_floor if noise_floor > 0 else 0
        
        if snr < 5:  # Pilot tone should be at least 5x above noise
            logger.warning(f"Weak pilot tone: SNR={snr:.1f}")
            return self.expected_freq
        
        logger.info(f"Pilot detected: {detected_freq:.2f}Hz (expected {self.expected_freq}Hz, SNR={snr:.1f})")
        
        self.measured_freq = detected_freq
        return detected_freq
    
    def calculate_drift_correction(self, detected_freq=None):
        """
        Calculate frequency correction factor based on pilot drift.
        
        Args:
            detected_freq: Measured pilot frequency (uses self.measured_freq if None)
            
        Returns:
            Correction ratio: multiply all frequencies by this
        """
        if detected_freq is None:
            detected_freq = self.measured_freq
        
        if detected_freq is None:
            logger.warning("No pilot frequency measured, cannot calculate drift")
            return 1.0
        
        # Drift ratio = what we got / what we expected
        # If we expected 500Hz but got 510Hz, player is running 1.02x fast
        # So we need to correct data frequencies by 1.02x
        drift = detected_freq / self.expected_freq
        
        self.drift_ratio = drift
        
        drift_percent = (drift - 1.0) * 100
        logger.info(f"Frequency drift: {drift_percent:+.2f}% (ratio={drift:.4f})")
        
        return drift
    
    def correct_frequency(self, measured_freq):
        """
        Correct a measured data frequency using drift ratio.
        
        Args:
            measured_freq: Frequency detected from audio
            
        Returns:
            Corrected frequency accounting for drift
        """
        # If player ran fast (drift > 1), frequencies are too high
        # Divide to bring them back down
        corrected = measured_freq / self.drift_ratio
        
        return corrected
    
    def get_drift_stats(self):
        """Get drift statistics for debugging."""
        return {
            'expected_freq': self.expected_freq,
            'measured_freq': self.measured_freq,
            'drift_ratio': self.drift_ratio,
            'drift_percent': (self.drift_ratio - 1.0) * 100,
            'is_drifted': abs(self.drift_ratio - 1.0) > 0.01  # >1% drift
        }


# Global pilot tone instance
_pilot_instance = None

def get_pilot_tone():
    """Get singleton pilot tone instance."""
    global _pilot_instance
    if _pilot_instance is None:
        _pilot_instance = PilotTone(pilot_freq=500, sample_rate=44100)
    return _pilot_instance
