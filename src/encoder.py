"""
Encoder Module - Text/Binary to Audio (256-FSK Modulation)
Converts files into WAV audio using frequency-shift keying
"""

import numpy as np
import soundfile as sf
from pathlib import Path
from typing import Optional
import logging
from tqdm import tqdm

from .config import config
from .protocol import (
    prepare_data, create_frames, generate_preamble,
    PREAMBLE_BYTE, END_OF_MESSAGE
)
from .dsp_utils import (
    byte_to_frequency, create_symbol_with_overlap,
    generate_tone, normalize_audio
)
from .pilot_tone import get_pilot_tone

logger = logging.getLogger(__name__)


class AudioEncoder:
    """Encodes data into 256-FSK modulated audio."""
    
    def __init__(self):
        # Load config
        self.sample_rate = config.get('signal', 'sample_rate')
        self.base_freq = config.get('signal', 'base_frequency')
        self.freq_step = config.get('signal', 'frequency_step')
        self.symbol_duration = config.get('signal', 'symbol_duration')
        self.overlap_factor = config.get('quality', 'overlap_factor')
        
        self.preamble_duration = config.get('preamble', 'duration')
        self.preamble_freq = config.get('preamble', 'frequency')
        self.preamble_reps = config.get('preamble', 'repetitions')
        
        self.frame_size = config.get('framing', 'frame_size')
        self.enable_compression = config.get('files', 'compression')
        self.add_metadata = config.get('files', 'add_metadata')
        
        logger.info(f"Encoder initialized: {self.base_freq}Hz + {self.freq_step}Hz steps, "
                   f"{self.symbol_duration*1000:.1f}ms symbols @ {self.sample_rate}Hz")
        
    def encode_file(self, input_path: str, output_path: str, 
                   show_progress: bool = True) -> dict:
        """
        Encode a file to WAV audio.
        
        Args:
            input_path: Path to input file (text or binary)
            output_path: Path to output WAV file
            show_progress: Show progress bar
            
        Returns:
            Dictionary with encoding statistics
        """
        input_path = Path(input_path)
        output_path = Path(output_path)
        
        # Read input file
        logger.info(f"Reading input file: {input_path}")
        with open(input_path, 'rb') as f:
            data = f.read()
        
        original_size = len(data)
        logger.info(f"Input size: {original_size} bytes")
        
        # Prepare data (compress, add header)
        filename = input_path.name if self.add_metadata else None
        prepared_data, header = prepare_data(
            data, 
            compress=self.enable_compression,
            filename=filename
        )
        
        # Create frames
        frames = create_frames(prepared_data, self.frame_size)
        
        # Convert to byte stream
        byte_stream = self._frames_to_bytes(header, frames)
        
        # Generate audio
        logger.info(f"Generating audio for {len(byte_stream)} bytes...")
        audio = self._bytes_to_audio(byte_stream, show_progress=show_progress)
        
        # Pilot tone already added in _bytes_to_audio()
        
        # Normalize and save
        audio = normalize_audio(audio, target_peak=0.8)
        
        logger.info(f"Saving to {output_path}")
        sf.write(output_path, audio, self.sample_rate)
        
        # Calculate statistics
        duration = len(audio) / self.sample_rate
        data_rate = original_size / duration
        
        stats = {
            'input_file': str(input_path),
            'output_file': str(output_path),
            'input_size_bytes': original_size,
            'compressed_size_bytes': len(prepared_data),
            'total_bytes_encoded': len(byte_stream),
            'num_frames': len(frames),
            'audio_duration_sec': duration,
            'data_rate_bytes_per_sec': data_rate,
            'sample_rate': self.sample_rate,
            'compression_ratio': original_size / len(prepared_data) if self.enable_compression else 1.0,
        }
        
        logger.info(f"Encoding complete: {duration:.1f}s audio, {data_rate:.1f} bytes/sec")
        
        return stats
    
    def _frames_to_bytes(self, header, frames) -> bytes:
        """Convert header and frames to byte stream for encoding."""
        byte_stream = bytearray()
        
        # Note: Preamble is added as audio tones, not bytes
        # So we DON'T add preamble bytes here
        
        # Add header
        byte_stream.extend(header.to_bytes())
        
        # Add frames
        for frame in frames:
            byte_stream.extend(frame.to_bytes())
        
        # Add end marker
        byte_stream.append(END_OF_MESSAGE)
        
        return bytes(byte_stream)
    
    def _bytes_to_audio(self, byte_stream: bytes, show_progress: bool = True) -> np.ndarray:
        """
        Convert byte stream to audio using 256-FSK.
        Each byte becomes one tone.
        """
        audio_segments = []
        
        # Log first bytes for debugging
        logger.debug(f"Encoding {len(byte_stream)} bytes")
        logger.debug(f"First 20 bytes: {list(byte_stream[:20])}")
        
        # Generate preamble tones (sync signal)
        for _ in range(self.preamble_reps):
            preamble_tone = generate_tone(
                self.preamble_freq,
                self.preamble_duration / self.preamble_reps,
                self.sample_rate,
                amplitude=0.7
            )
            audio_segments.append(preamble_tone)
        
        # Generate data tones
        iterator = tqdm(byte_stream, desc="Encoding bytes", disable=not show_progress)
        
        for byte_val in iterator:
            freq = byte_to_frequency(byte_val, self.base_freq, self.freq_step)
            
            # Create symbol with smooth transitions
            symbol = create_symbol_with_overlap(
                freq,
                self.symbol_duration,
                self.sample_rate,
                self.overlap_factor
            )
            
            audio_segments.append(symbol)
        
        # Concatenate all segments
        full_audio = np.concatenate(audio_segments)
        
        # Add pilot tone for frequency drift correction
        pilot_freq = 500  # Hz - low frequency, won't interfere with data (1000-8650 Hz)
        pilot_amplitude = 0.15  # Low amplitude to not interfere with data detection
        t = np.linspace(0, len(full_audio) / self.sample_rate, len(full_audio), endpoint=False)
        pilot_tone = pilot_amplitude * np.sin(2 * np.pi * pilot_freq * t)
        
        # Mix pilot tone with data audio
        full_audio = full_audio + pilot_tone
        
        logger.info(f"Added pilot tone at {pilot_freq} Hz for drift correction")
        
        return full_audio
    
    def encode_text(self, text: str, output_path: str, show_progress: bool = True) -> dict:
        """
        Encode text string directly to audio.
        
        Args:
            text: Text string to encode
            output_path: Path to output WAV file
            show_progress: Show progress bar
            
        Returns:
            Dictionary with encoding statistics
        """
        # Convert text to bytes
        data = text.encode('utf-8')
        
        # Prepare data
        prepared_data, header = prepare_data(
            data,
            compress=self.enable_compression,
            filename="direct_text.txt"
        )
        
        # Create frames
        frames = create_frames(prepared_data, self.frame_size)
        
        # Convert to byte stream
        byte_stream = self._frames_to_bytes(header, frames)
        
        # Generate audio
        logger.info(f"Generating audio for {len(text)} characters...")
        audio = self._bytes_to_audio(byte_stream, show_progress=show_progress)
        
        # Pilot tone already added in _bytes_to_audio()
        
        # Normalize and save
        audio = normalize_audio(audio, target_peak=0.8)
        
        logger.info(f"Saving to {output_path}")
        sf.write(output_path, audio, self.sample_rate)
        
        duration = len(audio) / self.sample_rate
        
        return {
            'text_length': len(text),
            'output_file': str(output_path),
            'audio_duration_sec': duration,
            'data_rate_bytes_per_sec': len(data) / duration,
        }
    
    def get_capacity_info(self) -> dict:
        """Get information about encoding capacity and speed."""
        symbols_per_sec = 1.0 / self.symbol_duration
        bytes_per_sec = symbols_per_sec
        
        max_freq = self.base_freq + (255 * self.freq_step)
        
        return {
            'base_frequency_hz': self.base_freq,
            'max_frequency_hz': max_freq,
            'frequency_step_hz': self.freq_step,
            'symbol_duration_ms': self.symbol_duration * 1000,
            'symbols_per_second': symbols_per_sec,
            'bytes_per_second': bytes_per_sec,
            'bits_per_second': bytes_per_sec * 8,
            'sample_rate': self.sample_rate,
            '1kb_encoding_time_sec': 1024 / bytes_per_sec,
            '1mb_encoding_time_sec': (1024 * 1024) / bytes_per_sec,
        }
