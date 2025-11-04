"""
Tests for DSP Utilities
"""

import pytest
import numpy as np
from src.dsp_utils import (
    generate_tone, byte_to_frequency, frequency_to_byte,
    detect_peak_frequency, detect_signal_strength
)


def test_generate_tone():
    """Test tone generation."""
    freq = 1000  # 1 kHz
    duration = 0.1  # 100 ms
    sample_rate = 44100
    
    tone = generate_tone(freq, duration, sample_rate)
    
    # Check length
    expected_samples = int(duration * sample_rate)
    assert len(tone) == expected_samples
    
    # Check amplitude range
    assert np.max(tone) <= 1.0
    assert np.min(tone) >= -1.0


def test_byte_to_frequency():
    """Test byte to frequency conversion."""
    base_freq = 1000
    freq_step = 30
    
    # Test byte 0
    freq = byte_to_frequency(0, base_freq, freq_step)
    assert freq == 1000
    
    # Test byte 65 ('A')
    freq = byte_to_frequency(65, base_freq, freq_step)
    assert freq == 1000 + (65 * 30)
    
    # Test byte 255
    freq = byte_to_frequency(255, base_freq, freq_step)
    assert freq == 1000 + (255 * 30)


def test_frequency_to_byte():
    """Test frequency to byte conversion."""
    base_freq = 1000
    freq_step = 30
    
    # Test round-trip
    for byte_val in [0, 65, 128, 255]:
        freq = byte_to_frequency(byte_val, base_freq, freq_step)
        recovered = frequency_to_byte(freq, base_freq, freq_step)
        assert recovered == byte_val


def test_detect_peak_frequency():
    """Test frequency detection from audio."""
    sample_rate = 44100
    target_freq = 2000  # 2 kHz
    duration = 0.1
    
    # Generate test tone
    tone = generate_tone(target_freq, duration, sample_rate)
    
    # Detect frequency
    detected_freq, magnitude = detect_peak_frequency(
        tone, sample_rate,
        min_freq=500, max_freq=5000
    )
    
    # Should be close to target (within FFT bin resolution)
    assert abs(detected_freq - target_freq) < 50  # 50 Hz tolerance


def test_detect_signal_strength():
    """Test signal strength detection."""
    # Silence
    silence = np.zeros(1000)
    strength = detect_signal_strength(silence)
    assert strength == 0.0
    
    # Full amplitude
    loud = np.ones(1000)
    strength = detect_signal_strength(loud)
    assert strength > 0.9


def test_byte_frequency_roundtrip():
    """Test full encode-decode cycle for all bytes."""
    base_freq = 1000
    freq_step = 30
    sample_rate = 44100
    duration = 0.06
    
    # Test a few representative bytes
    for byte_val in [0, 50, 100, 150, 200, 255]:
        # Encode
        freq = byte_to_frequency(byte_val, base_freq, freq_step)
        
        # Generate tone
        tone = generate_tone(freq, duration, sample_rate)
        
        # Detect frequency
        detected_freq, _ = detect_peak_frequency(
            tone, sample_rate,
            min_freq=base_freq - 100,
            max_freq=base_freq + (256 * freq_step) + 100
        )
        
        # Decode
        recovered_byte = frequency_to_byte(detected_freq, base_freq, freq_step)
        
        # Should match (with possible ±1 error due to FFT resolution)
        assert abs(recovered_byte - byte_val) <= 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
