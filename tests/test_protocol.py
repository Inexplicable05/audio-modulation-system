"""
Tests for Protocol Module
"""

import pytest
from src.protocol import (
    ProtocolHeader, Frame, prepare_data, create_frames,
    verify_and_reconstruct, MAGIC_NUMBER, VERSION
)


def test_header_creation():
    """Test header creation and serialization."""
    header = ProtocolHeader(
        original_size=1024,
        encoded_size=512,
        crc32=0x12345678,
        compressed=True,
        filename="test.txt"
    )
    
    assert header.original_size == 1024
    assert header.encoded_size == 512
    assert header.crc32 == 0x12345678
    assert header.is_compressed()
    assert header.has_metadata()
    assert header.filename == "test.txt"


def test_header_serialization():
    """Test header to_bytes and from_bytes."""
    original = ProtocolHeader(
        original_size=2048,
        encoded_size=1024,
        crc32=0xABCDEF01,
        compressed=False,
        filename="data.bin"
    )
    
    # Serialize
    data = original.to_bytes()
    
    # Deserialize
    restored, bytes_consumed = ProtocolHeader.from_bytes(data)
    
    assert restored.original_size == original.original_size
    assert restored.encoded_size == original.encoded_size
    assert restored.crc32 == original.crc32
    assert restored.is_compressed() == original.is_compressed()
    assert restored.filename == original.filename


def test_frame_creation():
    """Test frame creation."""
    payload = b"Hello, World!"
    frame = Frame(frame_num=0, payload=payload)
    
    assert frame.frame_num == 0
    assert frame.payload == payload
    assert frame.crc32 != 0


def test_frame_serialization():
    """Test frame to_bytes and from_bytes."""
    original = Frame(frame_num=5, payload=b"Test data")
    
    # Serialize
    data = original.to_bytes()
    
    # Deserialize
    restored = Frame.from_bytes(data)
    
    assert restored is not None
    assert restored.frame_num == original.frame_num
    assert restored.payload == original.payload
    assert restored.crc32 == original.crc32


def test_prepare_data_no_compression():
    """Test data preparation without compression."""
    test_data = b"Short text"
    
    prepared, header = prepare_data(test_data, compress=False)
    
    assert prepared == test_data
    assert header.original_size == len(test_data)
    assert header.encoded_size == len(test_data)
    assert not header.is_compressed()


def test_prepare_data_with_compression():
    """Test data preparation with compression."""
    # Large repetitive data (compresses well)
    test_data = b"A" * 1000
    
    prepared, header = prepare_data(test_data, compress=True)
    
    assert len(prepared) < len(test_data)  # Should be compressed
    assert header.original_size == len(test_data)
    assert header.is_compressed()


def test_create_frames():
    """Test frame creation from data."""
    test_data = b"X" * 1000
    frames = create_frames(test_data, frame_size=256)
    
    assert len(frames) == 4  # 1000 / 256 = 3.9 → 4 frames
    assert frames[0].frame_num == 0
    assert frames[-1].frame_num == 3


def test_verify_and_reconstruct():
    """Test data reconstruction from frames."""
    original_data = b"Test message for reconstruction"
    
    # Prepare
    prepared, header = prepare_data(original_data, compress=False)
    
    # Create frames
    frames = create_frames(prepared, frame_size=10)
    
    # Reconstruct
    reconstructed = verify_and_reconstruct(
        frames,
        expected_crc=header.crc32,
        compressed=False
    )
    
    assert reconstructed == prepared


def test_verify_and_reconstruct_with_compression():
    """Test reconstruction with compression."""
    original_data = b"A" * 500
    
    # Prepare with compression
    prepared, header = prepare_data(original_data, compress=True)
    
    # Create frames
    frames = create_frames(prepared, frame_size=50)
    
    # Reconstruct
    reconstructed = verify_and_reconstruct(
        frames,
        expected_crc=header.crc32,
        compressed=True
    )
    
    assert reconstructed == original_data  # Should match original


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
