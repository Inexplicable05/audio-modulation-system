"""
Decoder Module - Audio to Text/Binary (256-FSK Demodulation)
Extracts data from WAV files using FFT-based frequency detection
"""

import numpy as np
import soundfile as sf
from pathlib import Path
from typing import Optional, List
import logging
from tqdm import tqdm

from .config import config
from .protocol import (
    ProtocolHeader, Frame, verify_and_reconstruct,
    PREAMBLE_BYTE, END_OF_MESSAGE, FRAME_START, ProtocolError
)
from .dsp_utils import (
    frequency_to_byte, detect_peak_frequency, detect_signal_strength
)
from .pilot_tone import get_pilot_tone

logger = logging.getLogger(__name__)


class AudioDecoder:
    """Decodes 256-FSK modulated audio back to data."""
    
    def __init__(self):
        # Load config
        self.sample_rate = config.get('signal', 'sample_rate')
        self.base_freq = config.get('signal', 'base_frequency')
        self.freq_step = config.get('signal', 'frequency_step')
        self.symbol_duration = config.get('signal', 'symbol_duration')
        self.window_type = config.get('quality', 'window_type')
        
        self.preamble_freq = config.get('preamble', 'frequency')
        self.preamble_duration = config.get('preamble', 'duration')
        self.preamble_reps = config.get('preamble', 'repetitions')
        self.noise_threshold = config.get('live_decode', 'noise_threshold')
        
        # Calculate frequency bounds
        self.min_freq = self.base_freq - 50
        self.max_freq = self.base_freq + (256 * self.freq_step) + 50
        
        logger.info(f"Decoder initialized: detecting {self.min_freq}-{self.max_freq}Hz, "
                   f"{self.symbol_duration*1000:.1f}ms symbols")
        
    def decode_file(self, audio_path: str, output_path: Optional[str] = None,
                   show_progress: bool = True) -> dict:
        """
        Decode audio file to extract original data.
        
        Args:
            audio_path: Path to WAV file
            output_path: Path to save decoded file (optional, auto-generated if None)
            show_progress: Show progress bar
            
        Returns:
            Dictionary with decoding statistics and extracted data
        """
        audio_path = Path(audio_path)
        
        # Read audio file
        logger.info(f"Reading audio file: {audio_path}")
        audio, sample_rate = sf.read(audio_path)
        
        # Verify sample rate
        if sample_rate != self.sample_rate:
            logger.warning(f"Sample rate mismatch: {sample_rate} != {self.sample_rate}. "
                          f"Decoding may fail.")
        
        logger.info(f"Audio duration: {len(audio)/sample_rate:.2f}s")
        
        # Detect pilot tone and calculate frequency drift correction
        pilot = get_pilot_tone()
        detected_freq = pilot.detect_pilot_frequency(audio)
        drift_ratio = pilot.calculate_drift_correction(detected_freq)
        
        drift_stats = pilot.get_drift_stats()
        if drift_stats['is_drifted']:
            logger.warning(f"Frequency drift detected: {drift_stats['drift_percent']:+.2f}% - correcting...")
        
        # Decode audio to bytes (with drift correction applied internally)
        byte_stream, decode_stats = self._audio_to_bytes(audio, show_progress=show_progress)
        
        if not byte_stream:
            raise ValueError("Failed to decode any data from audio")
        
        # Search for magic number (AMFSK = [65, 77, 70, 83, 75])
        magic_pattern = b'AMFSK'
        magic_pos = byte_stream.find(magic_pattern)
        
        if magic_pos > 0:
            logger.info(f"Found magic number at offset {magic_pos}, adjusting byte stream")
            byte_stream = byte_stream[magic_pos:]
        elif magic_pos < 0:
            logger.warning("Magic number not found in byte stream, trying anyway...")
        
        # Parse protocol
        try:
            header, header_size = ProtocolHeader.from_bytes(byte_stream)
            logger.info(f"Header parsed: {header.original_size} bytes, "
                       f"compressed={header.is_compressed()}, "
                       f"filename='{header.filename}'")
        except ProtocolError as e:
            raise ValueError(f"Invalid header: {e}")
        
        # Extract frames
        frames = self._extract_frames(byte_stream[header_size:])
        logger.info(f"Extracted {len(frames)} frames")
        
        if not frames:
            raise ValueError("No valid frames found")
        
        # Reconstruct data
        try:
            data = verify_and_reconstruct(
                frames,
                header.crc32,
                compressed=header.is_compressed()
            )
            logger.info(f"Data verified successfully: {len(data)} bytes")
        except ProtocolError as e:
            raise ValueError(f"Data verification failed: {e}")
        
        # Save to file if requested
        if output_path:
            output_path = Path(output_path)
        elif header.filename:
            # Use filename from metadata, but ensure it's just the filename (no path)
            # This prevents directory path issues
            original_filename = Path(header.filename).name  # Get just the filename part
            output_path = Path(original_filename)
        else:
            # No output path and no metadata filename - use default
            output_path = audio_path.with_suffix('.decoded.txt')
        
        # Ensure we're not trying to write to a directory
        if output_path.exists() and output_path.is_dir():
            output_path = output_path / 'decoded_output.bin'
        
        logger.info(f"Saving decoded data to {output_path}")
        with open(output_path, 'wb') as f:
            f.write(data)
        
        # Calculate statistics
        stats = {
            'audio_file': str(audio_path),
            'output_file': str(output_path),
            'audio_duration_sec': len(audio) / sample_rate,
            'bytes_decoded': len(data),
            'num_frames': len(frames),
            'frame_errors': decode_stats['frame_errors'],
            'decode_success_rate': decode_stats['success_rate'],
            'original_filename': header.filename,
            'compressed': header.is_compressed(),
            'data': data,  # Include raw data in stats
        }
        
        stats.update(decode_stats)
        
        logger.info(f"Decoding complete: {len(data)} bytes, "
                   f"{decode_stats['success_rate']:.1f}% success rate")
        
        return stats
    
    def _audio_to_bytes(self, audio: np.ndarray, show_progress: bool = True) -> tuple:
        """
        Convert audio to byte stream using FFT detection.
        
        Returns:
            (byte_stream, statistics)
        """
        # Calculate symbol parameters
        samples_per_symbol = int(self.symbol_duration * self.sample_rate)
        
        # Find first strong symbol (skip preamble by detecting first data tone)
        # Look at symbols in chunks to find where strong signal starts
        num_total_symbols = len(audio) // samples_per_symbol
        preamble_symbols = 0
        
        for i in range(min(20, num_total_symbols)):  # Check first 20 symbols
            start_idx = i * samples_per_symbol
            end_idx = start_idx + samples_per_symbol
            symbol = audio[start_idx:end_idx]
            
            # Check if this is a strong data signal (not preamble)
            peak_freq, magnitude = detect_peak_frequency(
                symbol,
                self.sample_rate,
                min_freq=self.min_freq,
                max_freq=self.max_freq,
                window_type=self.window_type
            )
            
            # Data signals are much stronger than preamble
            if magnitude > 100:  # Strong signal threshold
                preamble_symbols = i
                logger.info(f"Found data start at symbol {i} ({i*self.symbol_duration:.3f}s)")
                break
        
        # Skip to data start
        if preamble_symbols > 0:
            skip_samples = preamble_symbols * samples_per_symbol
            audio = audio[skip_samples:]
            logger.info(f"Skipped {preamble_symbols} preamble symbols ({skip_samples} samples)")
        
        num_symbols = len(audio) // samples_per_symbol
        
        logger.info(f"Decoding {num_symbols} symbols ({samples_per_symbol} samples each)")
        
        byte_list = []
        weak_signals = 0
        uncertain_decodes = 0
        
        iterator = tqdm(range(num_symbols), desc="Decoding symbols", disable=not show_progress)
        
        for i in iterator:
            # Extract symbol
            start_idx = i * samples_per_symbol
            end_idx = start_idx + samples_per_symbol
            symbol = audio[start_idx:end_idx]
            
            # Check signal strength
            strength = detect_signal_strength(symbol)
            if strength < self.noise_threshold:
                weak_signals += 1
                continue
            
            # Detect frequency
            peak_freq, magnitude = detect_peak_frequency(
                symbol,
                self.sample_rate,
                min_freq=self.min_freq,
                max_freq=self.max_freq,
                window_type=self.window_type
            )
            
            # Apply drift correction if frequency was detected
            if peak_freq > 0:
                pilot = get_pilot_tone()
                corrected_freq = pilot.correct_frequency(peak_freq)
                
                # Convert corrected frequency to byte
                byte_val = frequency_to_byte(corrected_freq, self.base_freq, self.freq_step)
                byte_list.append(byte_val)
                
                # Check if decode seems uncertain (magnitude too low)
                if magnitude < 0.1:
                    uncertain_decodes += 1
            else:
                weak_signals += 1
        
        byte_stream = bytes(byte_list)
        
        # Log for debugging
        logger.debug(f"Decoded {len(byte_stream)} bytes")
        logger.debug(f"First 20 bytes: {list(byte_stream[:20])}")
        
        # Calculate statistics
        total_symbols = num_symbols
        decoded_symbols = len(byte_list)
        success_rate = (decoded_symbols / total_symbols * 100) if total_symbols > 0 else 0
        
        stats = {
            'total_symbols': total_symbols,
            'decoded_symbols': decoded_symbols,
            'weak_signals': weak_signals,
            'uncertain_decodes': uncertain_decodes,
            'success_rate': success_rate,
            'frame_errors': 0,  # Will be updated during frame extraction
        }
        
        logger.info(f"Decoded {decoded_symbols}/{total_symbols} symbols ({success_rate:.1f}%)")
        
        return byte_stream, stats
    
    def _extract_frames(self, byte_stream: bytes) -> List[Frame]:
        """
        Extract and validate frames from byte stream.
        """
        frames = []
        errors = 0
        pos = 0
        
        while pos < len(byte_stream):
            # Look for frame start marker
            try:
                start_pos = byte_stream.index(FRAME_START, pos)
            except ValueError:
                # No more frames
                break
            
            # Try to parse frame
            try:
                # Need at least 10 bytes for minimal frame
                if start_pos + 10 > len(byte_stream):
                    break
                
                # Find frame end (estimate max frame size)
                max_frame_size = 1024  # Generous estimate
                end_search = min(start_pos + max_frame_size, len(byte_stream))
                frame_data = byte_stream[start_pos:end_search]
                
                # Try to parse
                frame = Frame.from_bytes(frame_data)
                
                if frame:
                    frames.append(frame)
                    # Skip past this frame
                    frame_len = 5 + 5 + len(frame.payload)  # Headers + payload + CRC + end
                    pos = start_pos + frame_len
                else:
                    # CRC failed
                    errors += 1
                    pos = start_pos + 1
                    
            except ProtocolError as e:
                logger.debug(f"Frame parse error at {start_pos}: {e}")
                errors += 1
                pos = start_pos + 1
            except Exception as e:
                logger.debug(f"Unexpected error at {start_pos}: {e}")
                pos = start_pos + 1
        
        logger.info(f"Frame extraction: {len(frames)} valid, {errors} errors")
        
        return frames
    
    def decode_to_text(self, audio_path: str, show_progress: bool = True) -> str:
        """
        Decode audio file and return as text string.
        
        Args:
            audio_path: Path to WAV file
            show_progress: Show progress bar
            
        Returns:
            Decoded text
        """
        stats = self.decode_file(audio_path, output_path=None, show_progress=show_progress)
        
        # Try to decode as UTF-8 text
        try:
            text = stats['data'].decode('utf-8')
            return text
        except UnicodeDecodeError:
            raise ValueError("Decoded data is not valid UTF-8 text")
    
    def get_audio_info(self, audio_path: str) -> dict:
        """Get information about an audio file without decoding."""
        audio, sample_rate = sf.read(audio_path)
        
        duration = len(audio) / sample_rate
        samples_per_symbol = int(self.symbol_duration * sample_rate)
        estimated_symbols = len(audio) // samples_per_symbol
        estimated_bytes = estimated_symbols
        
        return {
            'duration_sec': duration,
            'sample_rate': sample_rate,
            'num_samples': len(audio),
            'estimated_symbols': estimated_symbols,
            'estimated_bytes': estimated_bytes,
            'estimated_kb': estimated_bytes / 1024,
        }
