"""
Protocol Module - Frame Structure, Header, CRC32, and Metadata
Handles all data packaging and verification for 256-FSK audio modulation.
"""

import struct
import zlib
from datetime import datetime
from typing import Tuple, Optional
import logging

from .error_correction import add_error_correction, remove_error_correction

logger = logging.getLogger(__name__)


class ProtocolError(Exception):
    """Raised when protocol validation fails."""
    pass


# Magic number to identify our format
MAGIC_NUMBER = b'AMFSK'  # Audio Modulation FSK
VERSION = 1

# Special byte values (reserved, not used for data)
PREAMBLE_BYTE = 0xAA      # 10101010 - Sync pattern
FRAME_START = 0xFF        # Frame delimiter
FRAME_END = 0xFE          # Frame end marker
END_OF_MESSAGE = 0xFD     # Transmission complete


class ProtocolHeader:
    """
    Header structure (31 bytes fixed + variable):
    - 5 bytes: Magic number (AMFSK)
    - 1 byte: Version
    - 1 byte: Flags (compression, metadata, etc.)
    - 8 bytes: Original data size (before compression)
    - 8 bytes: Encoded data size (after compression)
    - 4 bytes: Full payload CRC32
    - 4 bytes: Timestamp
    - 1 byte: Filename length (0 if none)
    - Variable: Filename (UTF-8)
    """
    
    HEADER_SIZE = 31  # Fixed part (5+1+1+8+8+4+4 = 31)
    
    # Flag bits
    FLAG_COMPRESSED = 0x01
    FLAG_HAS_METADATA = 0x02
    FLAG_RESERVED_1 = 0x04
    FLAG_RESERVED_2 = 0x08
    
    def __init__(self, original_size: int, encoded_size: int, 
                 crc32: int, compressed: bool = False,
                 filename: Optional[str] = None):
        self.magic = MAGIC_NUMBER
        self.version = VERSION
        self.flags = 0
        
        if compressed:
            self.flags |= self.FLAG_COMPRESSED
        if filename:
            self.flags |= self.FLAG_HAS_METADATA
            
        self.original_size = original_size
        self.encoded_size = encoded_size
        self.crc32 = crc32
        self.timestamp = int(datetime.now().timestamp())
        self.filename = filename or ""
        
    def to_bytes(self) -> bytes:
        """Serialize header to bytes."""
        # Fixed part
        header = struct.pack(
            '>5s B B Q Q I I',
            self.magic,
            self.version,
            self.flags,
            self.original_size,
            self.encoded_size,
            self.crc32,
            self.timestamp
        )
        
        # Variable part (filename)
        filename_bytes = self.filename.encode('utf-8')
        header += struct.pack('B', len(filename_bytes))
        header += filename_bytes
        
        return header
    
    @classmethod
    def from_bytes(cls, data: bytes) -> Tuple['ProtocolHeader', int]:
        """
        Deserialize header from bytes.
        Returns (header, bytes_consumed)
        """
        if len(data) < cls.HEADER_SIZE:
            raise ProtocolError(f"Insufficient data for header: {len(data)} < {cls.HEADER_SIZE}")
        
        # Parse fixed part
        magic, version, flags, orig_size, enc_size, crc32, timestamp = struct.unpack(
            '>5s B B Q Q I I', data[:cls.HEADER_SIZE]
        )
        
        if magic != MAGIC_NUMBER:
            raise ProtocolError(f"Invalid magic number: {magic} != {MAGIC_NUMBER}")
        
        if version != VERSION:
            raise ProtocolError(f"Unsupported version: {version}")
        
        # Parse filename
        filename_len = data[cls.HEADER_SIZE]
        filename_end = cls.HEADER_SIZE + 1 + filename_len
        
        if len(data) < filename_end:
            raise ProtocolError("Truncated filename in header")
        
        # Decode filename with error handling for corrupted data
        try:
            filename = data[cls.HEADER_SIZE + 1:filename_end].decode('utf-8')
        except UnicodeDecodeError as e:
            logger.warning(f"Filename contains invalid UTF-8: {e}, using 'errors=replace'")
            filename = data[cls.HEADER_SIZE + 1:filename_end].decode('utf-8', errors='replace')
        
        # Create header object
        header = cls.__new__(cls)
        header.magic = magic
        header.version = version
        header.flags = flags
        header.original_size = orig_size
        header.encoded_size = enc_size
        header.crc32 = crc32
        header.timestamp = timestamp
        header.filename = filename
        
        return header, filename_end
    
    def is_compressed(self) -> bool:
        return bool(self.flags & self.FLAG_COMPRESSED)
    
    def has_metadata(self) -> bool:
        return bool(self.flags & self.FLAG_HAS_METADATA)


class Frame:
    """
    Frame structure:
    - 1 byte: FRAME_START marker
    - 2 bytes: Frame number (0-65535)
    - 2 bytes: Payload length
    - N bytes: Payload data
    - 4 bytes: CRC32 of payload
    - 1 byte: FRAME_END marker
    """
    
    def __init__(self, frame_num: int, payload: bytes):
        self.frame_num = frame_num
        self.payload = payload
        self.crc32 = zlib.crc32(payload)
        
    def to_bytes(self) -> bytes:
        """Serialize frame to bytes."""
        frame = struct.pack('>B H H', FRAME_START, self.frame_num, len(self.payload))
        frame += self.payload
        frame += struct.pack('>I B', self.crc32, FRAME_END)
        return frame
    
    @classmethod
    def from_bytes(cls, data: bytes) -> Optional['Frame']:
        """
        Deserialize frame from bytes.
        Returns None if CRC fails.
        """
        if len(data) < 10:  # Minimum frame size
            raise ProtocolError("Frame too short")
        
        # Parse header
        start_marker = data[0]
        if start_marker != FRAME_START:
            raise ProtocolError(f"Invalid frame start: {start_marker:02x}")
        
        frame_num, payload_len = struct.unpack('>H H', data[1:5])
        
        # Extract payload and CRC
        payload_end = 5 + payload_len
        if len(data) < payload_end + 5:
            raise ProtocolError("Truncated frame")
        
        payload = data[5:payload_end]
        crc32, end_marker = struct.unpack('>I B', data[payload_end:payload_end + 5])
        
        if end_marker != FRAME_END:
            raise ProtocolError(f"Invalid frame end: {end_marker:02x}")
        
        # Verify CRC
        calculated_crc = zlib.crc32(payload)
        if calculated_crc != crc32:
            logger.warning(f"Frame {frame_num} CRC mismatch: {crc32:08x} != {calculated_crc:08x}")
            return None
        
        # Create frame
        frame = cls.__new__(cls)
        frame.frame_num = frame_num
        frame.payload = payload
        frame.crc32 = crc32
        
        return frame


def prepare_data(data: bytes, compress: bool = False, 
                 filename: Optional[str] = None) -> Tuple[bytes, ProtocolHeader]:
    """
    Prepare data for transmission.
    Returns (prepared_bytes, header)
    """
    original_size = len(data)
    
    # Compression
    if compress:
        compressed = zlib.compress(data, level=9)
        # Only use compression if it actually saves space
        if len(compressed) < len(data):
            data = compressed
            logger.info(f"Compressed {original_size} -> {len(data)} bytes ({100*len(data)/original_size:.1f}%)")
        else:
            compress = False
            logger.info("Compression skipped (no benefit)")
    
    # Calculate CRC BEFORE error correction (for original compressed data)
    crc32 = zlib.crc32(data)
    
    # Add Reed-Solomon error correction AFTER CRC calculation
    data_before_ec = len(data)
    data_with_ec = add_error_correction(data, nsym=32)
    logger.info(f"Added error correction: {data_before_ec} -> {len(data_with_ec)} bytes (+{len(data_with_ec)-data_before_ec} bytes, {100*(len(data_with_ec)-data_before_ec)/data_before_ec:.1f}% overhead)")
    
    # Create header (encoded_size includes error correction)
    header = ProtocolHeader(
        original_size=original_size,
        encoded_size=len(data_with_ec),
        crc32=crc32,
        compressed=compress,
        filename=filename
    )
    
    return data_with_ec, header


def create_frames(data: bytes, frame_size: int = 256) -> list[Frame]:
    """Split data into frames."""
    frames = []
    for i in range(0, len(data), frame_size):
        chunk = data[i:i + frame_size]
        frame_num = i // frame_size
        frames.append(Frame(frame_num, chunk))
    
    logger.info(f"Created {len(frames)} frames from {len(data)} bytes")
    return frames


def verify_and_reconstruct(frames: list[Frame], expected_crc: int, 
                          compressed: bool = False) -> bytes:
    """
    Reconstruct data from frames and verify integrity.
    Raises ProtocolError if verification fails.
    """
    # Sort frames by frame number
    frames.sort(key=lambda f: f.frame_num)
    
    # Reconstruct data (still has error correction codes)
    data_with_ec = b''.join(f.payload for f in frames)
    
    # Remove error correction and fix errors
    logger.info("Applying Reed-Solomon error correction...")
    corrected_data, num_errors, success = remove_error_correction(data_with_ec, nsym=32)
    
    if not success:
        raise ProtocolError(f"Error correction failed: Too many errors to repair (>16 byte errors per block)")
    
    if num_errors > 0:
        logger.info(f"[OK] Reed-Solomon repaired {num_errors} corrupted bytes")
    else:
        logger.info("No errors detected in transmission")
    
    # Verify CRC of corrected data
    actual_crc = zlib.crc32(corrected_data)
    if actual_crc != expected_crc:
        raise ProtocolError(f"Data CRC mismatch after correction: {expected_crc:08x} != {actual_crc:08x}")
    
    logger.info(f"[OK] CRC verified: {actual_crc:08x}")
    data = corrected_data
    
    # Decompress if needed
    if compressed:
        try:
            data = zlib.decompress(data)
            logger.info(f"Decompressed {len(data)} bytes")
        except zlib.error as e:
            raise ProtocolError(f"Decompression failed: {e}")
    
    return data


def generate_preamble(duration: float, frequency: float, sample_rate: int) -> bytes:
    """
    Generate preamble bytes (sync pattern).
    Returns list of PREAMBLE_BYTE values.
    """
    num_symbols = int(duration * sample_rate / (sample_rate * 0.060))  # Based on symbol duration
    return bytes([PREAMBLE_BYTE] * num_symbols)
