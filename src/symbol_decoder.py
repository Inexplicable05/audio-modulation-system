"""
Phase 3: Symbol Decoder
Decodes FSK symbols to raw bytes (no protocol parsing)
"""

import numpy as np
from typing import Optional, Callable, List
from collections import deque
import logging

from .dsp_utils import detect_peak_frequency, frequency_to_byte
from .pilot_tone import get_pilot_tone

logger = logging.getLogger(__name__)


class SymbolDecoder:
    """Decodes FSK audio symbols to raw bytes."""
    
    def __init__(self, sample_rate: int = 44100,
                 base_freq: int = 1000,
                 freq_step: int = 30,
                 symbol_duration: float = 0.060,
                 noise_threshold: float = 0.01):
        
        self.sample_rate = sample_rate
        self.base_freq = base_freq
        self.freq_step = freq_step
        self.symbol_duration = symbol_duration
        self.noise_threshold = noise_threshold
        
        # Calculate parameters
        self.samples_per_symbol = int(symbol_duration * sample_rate)
        self.min_freq = base_freq - 50
        self.max_freq = base_freq + (256 * freq_step) + 50
        
        # Buffer for audio samples
        self.audio_buffer = deque(maxlen=self.samples_per_symbol * 100)  # Buffer up to 100 symbols
        
        # Decoded bytes
        self.bytes_buffer = []
        
        # Preamble detection
        self.preamble_passed = False
        self.preamble_search_symbols = 20  # Search first 20 symbols for data start
        self.symbols_checked = 0  # How many symbols we've checked so far
        
        # Adaptive thresholding
        self.adaptive_threshold = 100  # Initial threshold
        self.preamble_magnitudes = []  # Store preamble magnitudes for calibration
        self.calibrated = False
        
        # Frequency drift correction
        self.frequency_drift = 0.0  # Hz offset to correct
        
        logger.info(f"Symbol decoder initialized: {self.samples_per_symbol} samples/symbol")
    
    def reset(self):
        """Reset decoder state."""
        self.audio_buffer.clear()
        self.bytes_buffer = []
        self.preamble_passed = False
        self.symbols_checked = 0
        self.adaptive_threshold = 100
        self.preamble_magnitudes = []
        self.calibrated = False
        self.frequency_drift = 0.0
        logger.debug("Decoder reset")
    
    def add_audio(self, audio_chunk: np.ndarray,
                  on_byte_decoded: Optional[Callable] = None) -> int:
        """
        Add audio samples and decode any complete symbols.
        
        Args:
            audio_chunk: New audio samples
            on_byte_decoded: Callback(byte_value, frequency, magnitude)
            
        Returns:
            Number of bytes decoded
        """
        # Add to buffer
        self.audio_buffer.extend(audio_chunk)
        
        bytes_decoded = 0
        
        # Process complete symbols
        while len(self.audio_buffer) >= self.samples_per_symbol:
            # Extract one symbol
            symbol = np.array(self.audio_buffer)[:self.samples_per_symbol]
            
            # Decode it
            byte_val, freq, mag = self._decode_symbol(symbol)
            
            if byte_val is not None:
                self.bytes_buffer.append(byte_val)
                bytes_decoded += 1
                logger.debug(f"Byte #{len(self.bytes_buffer)}: 0x{byte_val:02X}")
                
                if on_byte_decoded:
                    on_byte_decoded(byte_val, freq, mag)
            
            # Remove processed samples - NO OVERLAP for live decoding
            # (overlap causes duplicate byte detection)
            for _ in range(self.samples_per_symbol):
                if self.audio_buffer:
                    self.audio_buffer.popleft()
        
        return bytes_decoded
    
    def _decode_symbol(self, symbol: np.ndarray) -> tuple:
        """
        Decode a single symbol to a byte.
        
        Args:
            symbol: Audio samples for one symbol
            
        Returns:
            (byte_value, frequency, magnitude) or (None, 0, 0) if weak signal
        """
        # Check signal strength
        rms = np.sqrt(np.mean(symbol**2))
        
        if rms < self.noise_threshold:
            logger.debug(f"Symbol skipped: RMS {rms:.6f} < threshold {self.noise_threshold}")
            return (None, 0.0, 0.0)
        
        # Detect peak frequency
        peak_freq, magnitude = detect_peak_frequency(
            symbol, 
            self.sample_rate,
            min_freq=self.min_freq,
            max_freq=self.max_freq,
            window_type='hann'
        )
        
        # Apply frequency drift correction if available
        # Note: For live decoding, drift is typically not detectable from individual symbols
        # The pilot tone would need to be analyzed from a longer audio segment
        # For now, we use the drift_ratio if it was set externally (e.g., from file decoder)
        pilot_tone = get_pilot_tone()
        if pilot_tone.drift_ratio != 1.0:
            # Drift correction available, apply it
            peak_freq = pilot_tone.correct_frequency(peak_freq)
        
        # Skip preamble symbols until we see strong data signal (same as file decoder)
        if not self.preamble_passed:
            self.symbols_checked += 1
            
            # Collect preamble magnitudes for adaptive thresholding
            if self.symbols_checked <= self.preamble_search_symbols:
                self.preamble_magnitudes.append(magnitude)
            
            # Calibrate threshold after seeing a few symbols
            if self.symbols_checked == 10 and not self.calibrated:
                # Use median of preamble magnitudes as baseline
                if self.preamble_magnitudes:
                    median_mag = np.median(self.preamble_magnitudes)
                    # Data signal should be at least 2x preamble
                    self.adaptive_threshold = max(median_mag * 2.0, 50.0)
                    self.calibrated = True
                    logger.info(f"Adaptive threshold calibrated: {self.adaptive_threshold:.1f} (based on preamble median: {median_mag:.1f})")
            
            # Search first N symbols for strong data signal
            if self.symbols_checked <= self.preamble_search_symbols:
                # Use adaptive threshold if calibrated, else use default
                threshold = self.adaptive_threshold if self.calibrated else 100
                
                if magnitude > threshold:  # Strong data signal detected
                    self.preamble_passed = True
                    preamble_count = self.symbols_checked - 1  # How many we skipped
                    logger.info(f"[OK] Found data start at symbol #{self.symbols_checked} (skipped {preamble_count} preamble symbols, mag={magnitude:.1f}, threshold={threshold:.1f})")
                    # Continue to decode this first strong symbol
                else:
                    logger.debug(f"Symbol #{self.symbols_checked}: mag={magnitude:.1f} < {threshold:.1f}, skipping")
                    return (None, 0.0, 0.0)
            else:
                # Checked enough symbols without finding strong signal
                # Start decoding anyway (might be low-volume audio)
                self.preamble_passed = True
                logger.warning(f"No strong signal found in first {self.preamble_search_symbols} symbols, starting decode anyway")
                # Continue to decode this symbol
        
        # Accept any symbol with detected frequency (same as working file decoder)
        # Don't reject based on magnitude - just warn if uncertain
        if peak_freq <= 0:
            return (None, 0.0, 0.0)
        
        # Apply drift correction from pilot tone
        pilot = get_pilot_tone()
        corrected_freq = pilot.correct_frequency(peak_freq)
        
        # Convert corrected frequency to byte
        byte_val = frequency_to_byte(corrected_freq, self.base_freq, self.freq_step)
        
        if magnitude < 0.1:
            logger.debug(f"Uncertain decode: byte=0x{byte_val:02x} from {peak_freq:.1f}Hz (mag={magnitude:.3f} < 0.1)")
        else:
            logger.debug(f"Decoded byte: 0x{byte_val:02x} from {peak_freq:.1f}Hz (mag={magnitude:.1f})")
        
        return (byte_val, peak_freq, magnitude)
    
    def get_bytes(self) -> bytes:
        """Get all decoded bytes as bytes object."""
        return bytes(self.bytes_buffer)
    
    def get_byte_count(self) -> int:
        """Get number of bytes decoded."""
        return len(self.bytes_buffer)
    
    def get_hex_dump(self, bytes_per_line: int = 16) -> str:
        """
        Get hex dump of decoded bytes.
        
        Args:
            bytes_per_line: Number of bytes per line
            
        Returns:
            Formatted hex dump string
        """
        data = bytes(self.bytes_buffer)
        lines = []
        
        for i in range(0, len(data), bytes_per_line):
            chunk = data[i:i+bytes_per_line]
            
            # Hex representation
            hex_str = ' '.join(f'{b:02X}' for b in chunk)
            
            # ASCII representation
            ascii_str = ''.join(chr(b) if 32 <= b < 127 else '.' for b in chunk)
            
            # Address
            addr = f'{i:04X}'
            
            lines.append(f'{addr}  {hex_str:<48}  {ascii_str}')
        
        return '\n'.join(lines)
    
    def save_raw_bytes(self, filename: str):
        """Save decoded bytes to file."""
        data = bytes(self.bytes_buffer)
        with open(filename, 'wb') as f:
            f.write(data)
        logger.info(f"Saved {len(data)} bytes to {filename}")
