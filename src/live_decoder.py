"""
Live Decoder - Integrated 4-Phase Audio Decoder
Combines: AudioMonitor -> SignalDetector -> SymbolDecoder -> ProtocolParser
"""
import numpy as np
import sounddevice as sd
from typing import Optional, Callable
from scipy import signal as scipy_signal
import logging
from .audio_monitor import AudioMonitor
from .signal_detector import SignalDetector
from .symbol_decoder import SymbolDecoder
from .protocol_parser import ProtocolParser
from .config import config

logger = logging.getLogger(__name__)

class LiveDecoder:
    """4-phase live decoder integration."""
    
    def __init__(self):
        self.sample_rate = config.get('signal', 'sample_rate')
        self.chunk_duration = config.get('live_decode', 'chunk_duration')
        self.monitor = AudioMonitor(self.sample_rate)
        self.signal_detector = SignalDetector(
            self.sample_rate,
            config.get('signal', 'base_frequency'),
            config.get('signal', 'frequency_step')
        )
        self.symbol_decoder = SymbolDecoder(
            self.sample_rate,
            config.get('signal', 'base_frequency'),
            config.get('signal', 'frequency_step'),
            config.get('signal', 'symbol_duration'),
            config.get('live_decode', 'noise_threshold')
        )
        self.protocol_parser = ProtocolParser()
        self.is_recording = False
        self.device_sample_rate = None
        logger.info("LiveDecoder initialized")
    
    def list_devices(self):
        return self.monitor.list_devices()
    
    def test_device(self, device_index=None, duration=5.0, on_level_update=None):
        return self.monitor.test_device(device_index, duration, on_level_update)
    
    def start_recording(self, device_index=None, on_status_update=None, on_byte_decoded=None):
        self.is_recording = True
        self.symbol_decoder.reset()
        self.protocol_parser.reset()
        
        if device_index is not None:
            device_info = sd.query_devices(device_index)
            self.device_sample_rate = int(device_info['default_samplerate'])
        else:
            self.device_sample_rate = self.sample_rate
        
        resample_ratio = self.sample_rate / self.device_sample_rate
        needs_resampling = abs(resample_ratio - 1.0) > 0.01
        chunk_size = int(self.chunk_duration * self.device_sample_rate)
        
        def audio_callback(indata, frames, time_info, status):
            if status:
                logger.warning(f"Audio status: {status}")
            
            audio_chunk = indata[:, 0] if indata.ndim > 1 else indata
            
            if needs_resampling:
                num_samples = int(len(audio_chunk) * resample_ratio)
                audio_chunk = scipy_signal.resample(audio_chunk, num_samples)
            
            peak = float(np.max(np.abs(audio_chunk)))
            rms = float(np.sqrt(np.mean(audio_chunk**2)))
            
            if on_status_update:
                on_status_update({'type': 'audio_level', 'peak': peak, 'rms': rms})
            
            samples_per_symbol = int(config.get('signal', 'symbol_duration') * self.sample_rate)
            if len(audio_chunk) >= samples_per_symbol:
                is_signal, analysis = self.signal_detector.is_encoded_signal(audio_chunk[:samples_per_symbol])
                if on_status_update:
                    on_status_update({'type': 'signal_detection', 'is_signal': is_signal, 'peak_freq': analysis['peak_freq'], 'in_range_ratio': analysis['in_range_ratio']})
            
            def byte_callback(byte_val, freq, mag):
                if on_byte_decoded:
                    on_byte_decoded(byte_val, freq, mag)
                if on_status_update:
                    on_status_update({'type': 'byte_decoded', 'byte': byte_val, 'frequency': freq, 'magnitude': mag, 'total_bytes': self.symbol_decoder.get_byte_count()})
            
            self.symbol_decoder.add_audio(audio_chunk, byte_callback)
        
        try:
            with sd.InputStream(device=device_index, samplerate=self.device_sample_rate, channels=1, callback=audio_callback, blocksize=chunk_size):
                logger.info("Recording...")
                while self.is_recording:
                    sd.sleep(100)
        except KeyboardInterrupt:
            logger.info("Stopped by user")
        finally:
            self.is_recording = False
    
    def stop_recording(self):
        self.is_recording = False
    
    def get_raw_bytes(self):
        return self.symbol_decoder.get_bytes()
    
    def get_hex_dump(self):
        return self.symbol_decoder.get_hex_dump()
    
    def parse_protocol(self):
        raw_bytes = self.symbol_decoder.get_bytes()
        return self.protocol_parser.parse(raw_bytes)
    
    def get_decoded_text(self):
        return self.protocol_parser.get_text()
