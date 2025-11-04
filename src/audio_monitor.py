"""
Phase 1: Audio Monitor
Real-time audio level monitoring and device validation
"""

import numpy as np
import sounddevice as sd
from typing import Optional, Callable, List, Dict
import time
import logging

logger = logging.getLogger(__name__)


class AudioMonitor:
    """Real-time audio level monitoring with visual feedback."""
    
    def __init__(self, sample_rate: int = 44100):
        self.sample_rate = sample_rate
        self.is_monitoring = False
        
    def list_devices(self) -> List[Dict]:
        """Get list of available audio input devices (filtered for usability)."""
        devices = sd.query_devices()
        input_devices = []
        seen_names = {}  # Track by base name to detect duplicates
        
        # Exclude these non-functional device types
        exclude_keywords = [
            'mapper', 'driver', 'system32\\drivers', '@system32',
            'input ()', 'output ()', 'pc speaker', 'hands-free'
        ]
        
        for i, device in enumerate(devices):
            if device['max_input_channels'] > 0:
                name = device['name'].strip()
                name_lower = name.lower()
                
                # Skip if contains excluded keywords
                if any(keyword in name_lower for keyword in exclude_keywords):
                    continue
                
                # Skip devices with empty/minimal names or ending with ()
                if not name or name == '()' or len(name) < 3 or name.endswith('()'):
                    continue
                
                # Extract base name (remove manufacturer details for duplicate detection)
                # e.g., "Stereo Mix (Realtek(R) Audio)" -> "stereo mix"
                base_name = name_lower.split('(')[0].strip()
                
                # For duplicate detection: keep the one with simpler/cleaner name
                if base_name in seen_names:
                    existing_idx = seen_names[base_name]
                    existing_name = input_devices[existing_idx]['name']
                    # Keep shorter name (usually cleaner)
                    if len(name) < len(existing_name):
                        # Replace with cleaner version
                        input_devices[existing_idx] = {
                            'index': i,
                            'name': name,
                            'channels': device['max_input_channels'],
                            'sample_rate': device['default_samplerate'],
                        }
                    continue
                
                # Add new device
                seen_names[base_name] = len(input_devices)
                input_devices.append({
                    'index': i,
                    'name': name,
                    'channels': device['max_input_channels'],
                    'sample_rate': device['default_samplerate'],
                })
        
        return input_devices
    
    def get_device_info(self, device_index: Optional[int] = None) -> Dict:
        """Get detailed info about a device."""
        device = sd.query_devices(device_index)
        return {
            'name': device['name'],
            'sample_rate': device['default_samplerate'],
            'channels': device['max_input_channels'],
            'index': device_index
        }
    
    def test_device(self, device_index: Optional[int] = None, 
                    duration: float = 5.0,
                    on_level_update: Optional[Callable] = None) -> Dict:
        """
        Test device by recording audio and showing live levels.
        
        Args:
            device_index: Device to test (None = default)
            duration: Test duration in seconds
            on_level_update: Callback(peak, rms, timestamp)
            
        Returns:
            Statistics dict with peak, rms, average levels
        """
        logger.info(f"Testing device {device_index} for {duration}s")
        
        peaks = []
        rms_values = []
        
        self.is_monitoring = True
        start_time = time.time()
        
        def callback(indata, frames, time_info, status):
            if status:
                logger.warning(f"Audio callback status: {status}")
            
            # Get mono audio
            audio = indata[:, 0] if indata.ndim > 1 else indata
            
            # Calculate levels
            peak = float(np.max(np.abs(audio)))
            rms = float(np.sqrt(np.mean(audio**2)))
            
            peaks.append(peak)
            rms_values.append(rms)
            
            # Callback
            if on_level_update:
                elapsed = time.time() - start_time
                on_level_update(peak, rms, elapsed)
            
            # Stop if duration exceeded
            if time.time() - start_time >= duration:
                raise sd.CallbackStop()
        
        try:
            # Get device sample rate
            device_info = sd.query_devices(device_index)
            device_sr = int(device_info['default_samplerate'])
            
            with sd.InputStream(
                device=device_index,
                channels=1,
                samplerate=device_sr,
                blocksize=2048,
                callback=callback
            ):
                # Keep stream alive
                while self.is_monitoring and (time.time() - start_time) < duration:
                    sd.sleep(100)
                    
        except sd.CallbackStop:
            pass
        except Exception as e:
            logger.error(f"Device test error: {e}")
            raise
        finally:
            self.is_monitoring = False
        
        # Calculate statistics
        if peaks:
            stats = {
                'peak_max': max(peaks),
                'peak_avg': np.mean(peaks),
                'rms_max': max(rms_values),
                'rms_avg': np.mean(rms_values),
                'duration': duration,
                'samples': len(peaks)
            }
        else:
            stats = {
                'peak_max': 0.0,
                'peak_avg': 0.0,
                'rms_max': 0.0,
                'rms_avg': 0.0,
                'duration': duration,
                'samples': 0
            }
        
        logger.info(f"Device test complete: peak={stats['peak_max']:.4f}, rms={stats['rms_avg']:.4f}")
        return stats
    
    def stop(self):
        """Stop monitoring."""
        self.is_monitoring = False
    
    @staticmethod
    def draw_level_bar(value: float, width: int = 20, threshold: float = 0.01) -> str:
        """
        Draw a visual level bar.
        
        Args:
            value: Level value (0.0 to 1.0)
            width: Bar width in characters
            threshold: Minimum value to show as "good"
            
        Returns:
            Visual bar string
        """
        filled = int(value * width)
        bar = '█' * filled + '░' * (width - filled)
        
        # Status indicator
        if value > threshold:
            status = '✓ GOOD'
        else:
            status = '✗ LOW'
        
        return f"{bar} {value:.3f} {status}"
