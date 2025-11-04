"""
Error Correction Module - Reed-Solomon FEC
Professional-grade forward error correction for FSK transmission
"""

import logging
from reedsolo import RSCodec, ReedSolomonError

logger = logging.getLogger(__name__)


class ErrorCorrection:
    """
    Reed-Solomon error correction.
    Used in: CDs, DVDs, QR codes, Satellite communication
    
    Provides powerful error correction with ~12-14% overhead.
    """
    
    def __init__(self, nsym=32):
        """
        Initialize RS encoder/decoder.
        
        Args:
            nsym: Number of error correction symbols (default 32)
                  Can correct up to nsym/2 byte errors
                  Overhead = nsym bytes per 255-byte block
        """
        self.nsym = nsym
        self.codec = RSCodec(nsym)
        self.max_correctable = nsym // 2
        
        overhead_percent = (nsym / (255 - nsym)) * 100
        logger.info(f"Error correction initialized: RS({255},{255-nsym})")
        logger.info(f"Can correct up to {self.max_correctable} byte errors per block")
        logger.info(f"Overhead: ~{overhead_percent:.1f}%")
    
    def encode(self, data: bytes) -> bytes:
        """
        Add error correction to data.
        
        Args:
            data: Original data bytes
            
        Returns:
            Data with error correction codes appended
        """
        try:
            encoded = self.codec.encode(data)
            overhead = len(encoded) - len(data)
            logger.debug(f"RS encoded: {len(data)} → {len(encoded)} bytes (+{overhead} bytes, +{overhead/len(data)*100:.1f}%)")
            return encoded
        except Exception as e:
            logger.error(f"RS encoding failed: {e}")
            return data
    
    def decode(self, data: bytes) -> tuple:
        """
        Decode and correct errors in data.
        
        Args:
            data: Encoded data with error correction
            
        Returns:
            Tuple of (corrected_data, errors_corrected, success)
        """
        try:
            # Ensure data is bytes
            if isinstance(data, bytearray):
                data = bytes(data)
            
            # Decode with error correction
            corrected, _, errata_pos = self.codec.decode(data)
            
            # Calculate number of errors from errata positions
            num_errors = len(errata_pos) if errata_pos else 0
            
            if num_errors > 0:
                logger.info(f"[OK] Reed-Solomon corrected {num_errors} byte errors")
            else:
                logger.debug("RS decode: No errors detected")
            
            return (bytes(corrected), num_errors, True)
            
        except ReedSolomonError as e:
            # Too many errors to correct
            logger.error(f"RS decode failed: Too many errors to correct ({e})")
            return (data, -1, False)
        
        except Exception as e:
            logger.error(f"RS decode error: {e}")
            import traceback
            traceback.print_exc()
            return (data, -1, False)
    
    def get_overhead(self) -> int:
        """Get the overhead bytes added per block."""
        return self.nsym
    
    def get_max_correctable(self) -> int:
        """Get maximum correctable errors per block."""
        return self.max_correctable


# Singleton instance
_ec_instance = None

def get_error_correction(nsym=32):
    """Get singleton error correction instance."""
    global _ec_instance
    if _ec_instance is None or _ec_instance.nsym != nsym:
        _ec_instance = ErrorCorrection(nsym)
    return _ec_instance


def add_error_correction(data: bytes, nsym: int = 32) -> bytes:
    """
    Convenience function to add error correction to data.
    
    Args:
        data: Original data
        nsym: Number of error correction symbols
        
    Returns:
        Data with error correction
    """
    ec = get_error_correction(nsym)
    return ec.encode(data)


def remove_error_correction(data: bytes, nsym: int = 32) -> tuple:
    """
    Convenience function to decode and correct errors.
    
    Args:
        data: Encoded data with error correction
        nsym: Number of error correction symbols
        
    Returns:
        Tuple of (corrected_data, errors_fixed, success)
    """
    ec = get_error_correction(nsym)
    return ec.decode(data)
