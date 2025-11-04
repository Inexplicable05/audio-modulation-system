"""
Phase 4: Protocol Parser
Parses AMFSK protocol from raw bytes
"""

from typing import Optional, Dict
import logging

from .protocol import ProtocolHeader, Frame, verify_and_reconstruct, ProtocolError

logger = logging.getLogger(__name__)


class ProtocolParser:
    """Parses AMFSK protocol from raw byte stream."""
    
    def __init__(self):
        self.reset()
    
    def reset(self):
        """Reset parser state."""
        self.raw_bytes = b''
        self.header = None
        self.frames = []
        self.decoded_data = None
        self.decoded_text = None
        self.errors = []
    
    def parse(self, raw_bytes: bytes) -> Dict:
        """
        Parse raw bytes using AMFSK protocol.
        
        Args:
            raw_bytes: Raw decoded bytes
            
        Returns:
            Dict with parsing results and status
        """
        self.reset()
        self.raw_bytes = raw_bytes
        
        result = {
            'success': False,
            'header': None,
            'frames_found': 0,
            'frames_valid': 0,
            'data': None,
            'text': None,
            'errors': []
        }
        
        if len(raw_bytes) == 0:
            result['errors'].append("No bytes to parse")
            return result
        
        # Step 1: Find magic number
        magic_pos = raw_bytes.find(b'AMFSK')
        
        if magic_pos < 0:
            result['errors'].append("Magic number 'AMFSK' not found in byte stream")
            logger.error(f"Magic number not found. First 20 bytes: {list(raw_bytes[:20])}")
            return result
        
        if magic_pos > 0:
            logger.info(f"Magic number found at offset {magic_pos}, adjusting")
            raw_bytes = raw_bytes[magic_pos:]
        
        # Step 2: Parse header
        try:
            header, header_size = ProtocolHeader.from_bytes(raw_bytes)
            self.header = header
            result['header'] = {
                'filename': header.filename,
                'original_size': header.original_size,
                'compressed': header.is_compressed(),
                'timestamp': header.timestamp,
                'crc32': header.crc32
            }
            logger.info(f"Header parsed: {header.original_size} bytes, compressed={header.is_compressed()}")
        except ProtocolError as e:
            result['errors'].append(f"Header parse error: {e}")
            logger.error(f"Failed to parse header: {e}")
            return result
        except Exception as e:
            result['errors'].append(f"Unexpected header error: {e}")
            logger.error(f"Unexpected header error: {e}")
            return result
        
        # Step 3: Extract frames
        remaining = raw_bytes[header_size:]
        frames = []
        valid_frames = 0
        
        while len(remaining) >= 10:  # Minimum frame size
            try:
                frame = Frame.from_bytes(remaining)
                if frame:
                    frames.append(frame)
                    valid_frames += 1
                    # Skip to next frame
                    frame_size = 5 + len(frame.payload) + 5  # header + payload + footer
                    remaining = remaining[frame_size:]
                else:
                    # CRC validation failed
                    logger.warning("Frame CRC validation failed")
                    break
            except Exception as e:
                logger.warning(f"Frame parsing stopped: {e}")
                break
        
        self.frames = frames
        result['frames_found'] = len(frames)
        result['frames_valid'] = valid_frames
        
        logger.info(f"Extracted {valid_frames} valid frames")
        
        if valid_frames == 0:
            result['errors'].append("No valid frames extracted")
            return result
        
        # Step 4: Reconstruct data
        try:
            data = verify_and_reconstruct(
                frames,
                header.crc32,
                compressed=header.is_compressed()
            )
            self.decoded_data = data
            result['data'] = data
            logger.info(f"Data reconstructed: {len(data)} bytes")
        except ProtocolError as e:
            result['errors'].append(f"Reconstruction error: {e}")
            logger.error(f"Failed to reconstruct: {e}")
            return result
        except Exception as e:
            result['errors'].append(f"Unexpected reconstruction error: {e}")
            logger.error(f"Unexpected reconstruction error: {e}")
            return result
        
        # Step 5: Decode as text
        try:
            text = data.decode('utf-8')
            self.decoded_text = text
            result['text'] = text
            result['success'] = True
            logger.info(f"Decoded as UTF-8 text: {len(text)} characters")
        except UnicodeDecodeError:
            # Binary data
            result['text'] = f"<Binary data: {len(data)} bytes>"
            result['success'] = True
            logger.info("Decoded as binary data")
        
        return result
    
    def get_statistics(self) -> Dict:
        """Get parsing statistics."""
        return {
            'raw_bytes': len(self.raw_bytes),
            'header_parsed': self.header is not None,
            'frames_extracted': len(self.frames),
            'data_size': len(self.decoded_data) if self.decoded_data else 0,
            'text_length': len(self.decoded_text) if self.decoded_text else 0,
            'errors': len(self.errors)
        }
    
    def get_text(self) -> Optional[str]:
        """Get decoded text (if available)."""
        return self.decoded_text
    
    def get_data(self) -> Optional[bytes]:
        """Get decoded data (if available)."""
        return self.decoded_data
