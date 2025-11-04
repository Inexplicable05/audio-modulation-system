#!/usr/bin/env python3
"""
Audio Modulation - Interactive CLI Shell
Professional 256-FSK Data-over-Audio System
"""

import os
import sys
from pathlib import Path
import logging
from datetime import datetime
import pyperclip
from colorama import init, Fore, Style, Back

# Initialize colorama for Windows
init(autoreset=True)

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / 'src'))

from src.encoder import AudioEncoder
from src.decoder import AudioDecoder
from src.live_decoder import LiveDecoder
from src.config import config


# Setup logging
def setup_logging():
    """Configure logging system."""
    log_dir = Path(__file__).parent / config.get('logging', 'log_dir')
    log_dir.mkdir(exist_ok=True)
    
    log_level = getattr(logging, config.get('logging', 'level'))
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.WARNING)  # Only warnings to console
    
    # File handler
    log_file = log_dir / f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    file_handler = logging.FileHandler(log_file)
    file_handler.setLevel(log_level)
    
    # Format
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    console_handler.setFormatter(formatter)
    file_handler.setFormatter(formatter)
    
    # Root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)
    
    return log_file


def print_banner():
    """Print application banner."""
    banner = f"""
{Fore.CYAN}╔════════════════════════════════════════════════════════════════╗
║                                                                ║
║        {Fore.YELLOW}🎵  AUDIO MODULATION SYSTEM  🎵{Fore.CYAN}                        ║
║                                                                ║
║           {Fore.WHITE}Professional 256-FSK Data Transmission{Fore.CYAN}              ║
║                                                                ║
╚════════════════════════════════════════════════════════════════╝{Style.RESET_ALL}
    """
    print(banner)


def print_menu():
    """Print main menu."""
    menu = f"""
{Fore.GREEN}╔═══════════════════ MAIN MENU ═══════════════════╗{Style.RESET_ALL}

  {Fore.YELLOW}1.{Fore.WHITE} Encode Text/File → Audio (WAV){Style.RESET_ALL}
  {Fore.YELLOW}2.{Fore.WHITE} Decode Audio (WAV) → Text/File{Style.RESET_ALL}
  {Fore.YELLOW}3.{Fore.WHITE} Live Decode (Microphone){Style.RESET_ALL}
  {Fore.YELLOW}4.{Fore.WHITE} Test Audio Device{Style.RESET_ALL}
  {Fore.YELLOW}5.{Fore.WHITE} System Information{Style.RESET_ALL}
  {Fore.YELLOW}6.{Fore.WHITE} Capacity Calculator{Style.RESET_ALL}
  {Fore.YELLOW}0.{Fore.WHITE} Exit{Style.RESET_ALL}

{Fore.GREEN}╚═════════════════════════════════════════════════╝{Style.RESET_ALL}
    """
    print(menu)


def encode_menu():
    """Encode text or file to audio."""
    print(f"\n{Fore.CYAN}═══ ENCODE: TEXT/FILE → AUDIO ═══{Style.RESET_ALL}\n")
    
    # Input type
    print(f"{Fore.YELLOW}Input type:{Style.RESET_ALL}")
    print(f"  1. {Fore.WHITE}File (TXT, JPG, PNG, PDF, any type){Style.RESET_ALL}")
    print(f"  2. {Fore.WHITE}Direct text input{Style.RESET_ALL}")
    
    choice = input(f"\n{Fore.GREEN}→{Style.RESET_ALL} Select input type (1-2): ").strip()
    
    encoder = AudioEncoder()
    
    try:
        if choice == '1':
            # File input (any type - text or binary)
            input_path = input(f"{Fore.GREEN}→{Style.RESET_ALL} Input file path: ").strip().strip('"')
            
            if not Path(input_path).exists():
                print(f"{Fore.RED}✗ File not found: {input_path}{Style.RESET_ALL}")
                return
            
            # Output path
            default_output = Path(input_path).stem + "_encoded.wav"
            output_path_input = input(f"{Fore.GREEN}→{Style.RESET_ALL} Output WAV path [{default_output}]: ").strip().strip('"')
            
            if not output_path_input:
                output_path = default_output
            else:
                output_path = output_path_input
            
            # Ensure it's a file path with .wav extension
            output_path = Path(output_path)
            
            # Check if it looks like a directory (exists and is dir, or ends with separator)
            if (output_path.exists() and output_path.is_dir()) or str(output_path).endswith(('\\', '/')):
                # It's a directory, append default filename
                output_path = output_path / default_output
            elif not output_path.suffix:
                # No extension, add .wav
                output_path = Path(str(output_path) + ".wav")
            elif output_path.suffix.lower() != '.wav':
                # Wrong extension, change to .wav
                output_path = output_path.with_suffix('.wav')
            
            output_path = str(output_path)
            
            # Ensure output directory exists
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            
            # Encode
            print(f"\n{Fore.YELLOW}Encoding...{Style.RESET_ALL}")
            stats = encoder.encode_file(input_path, output_path, show_progress=True)
            
            # Print results
            print(f"\n{Fore.GREEN}✓ Encoding complete!{Style.RESET_ALL}\n")
            print(f"  Input:       {stats['input_file']}")
            print(f"  Output:      {stats['output_file']}")
            print(f"  Input size:  {stats['input_size_bytes']:,} bytes")
            print(f"  Duration:    {stats['audio_duration_sec']:.2f} seconds")
            print(f"  Data rate:   {stats['data_rate_bytes_per_sec']:.1f} bytes/sec")
            if stats['compression_ratio'] > 1:
                print(f"  Compression: {stats['compression_ratio']:.1f}x")
            
        elif choice == '2':
            # Direct text input
            print(f"\n{Fore.YELLOW}Enter text (press Ctrl+Z then Enter on Windows, Ctrl+D on Unix to finish):{Style.RESET_ALL}")
            lines = []
            try:
                while True:
                    line = input()
                    lines.append(line)
            except EOFError:
                pass
            
            text = '\n'.join(lines)
            
            if not text.strip():
                print(f"{Fore.RED}✗ No text entered{Style.RESET_ALL}")
                return
            
            # Output path
            default_output = "text_encoded.wav"
            output_path = input(f"\n{Fore.GREEN}→{Style.RESET_ALL} Output WAV path [{default_output}]: ").strip().strip('"')
            
            if not output_path:
                output_path = default_output
            
            # Ensure it's a file path with .wav extension
            output_path = Path(output_path)
            if output_path.is_dir() or not output_path.suffix:
                output_path = output_path / default_output if output_path.is_dir() else Path(str(output_path) + ".wav")
            elif output_path.suffix.lower() != '.wav':
                output_path = output_path.with_suffix('.wav')
            
            output_path = str(output_path)
            
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            
            # Encode
            print(f"\n{Fore.YELLOW}Encoding...{Style.RESET_ALL}")
            stats = encoder.encode_text(text, output_path, show_progress=True)
            
            # Print results
            print(f"\n{Fore.GREEN}✓ Encoding complete!{Style.RESET_ALL}\n")
            print(f"  Text length: {stats['text_length']} characters")
            print(f"  Output:      {stats['output_file']}")
            print(f"  Duration:    {stats['audio_duration_sec']:.2f} seconds")
            print(f"  Data rate:   {stats['data_rate_bytes_per_sec']:.1f} bytes/sec")
        
        else:
            print(f"{Fore.RED}✗ Invalid choice{Style.RESET_ALL}")
            
    except Exception as e:
        print(f"\n{Fore.RED}✗ Error: {e}{Style.RESET_ALL}")
        logging.exception("Encoding error")


def decode_menu():
    """Decode audio file to text/file."""
    print(f"\n{Fore.CYAN}═══ DECODE: AUDIO → TEXT/FILE ═══{Style.RESET_ALL}\n")
    
    # Input file
    input_path = input(f"{Fore.GREEN}→{Style.RESET_ALL} Input WAV file path: ").strip().strip('"')
    
    if not Path(input_path).exists():
        print(f"{Fore.RED}✗ File not found: {input_path}{Style.RESET_ALL}")
        return
    
    decoder = AudioDecoder()
    
    try:
        # Get audio info first
        print(f"\n{Fore.YELLOW}Analyzing audio...{Style.RESET_ALL}")
        info = decoder.get_audio_info(input_path)
        print(f"  Duration:        {info['duration_sec']:.2f} seconds")
        print(f"  Estimated data:  ~{info['estimated_bytes']:,} bytes (~{info['estimated_kb']:.1f} KB)")
        
        # Ask for output path
        print(f"\n{Fore.YELLOW}Output options:{Style.RESET_ALL}")
        print(f"  1. Auto-save to file (uses original filename from metadata)")
        print(f"  2. Specify custom output path")
        print(f"  3. Preview only (no save)")
        
        output_choice = input(f"\n{Fore.GREEN}→{Style.RESET_ALL} Select option (1-3) [1]: ").strip()
        if not output_choice:
            output_choice = '1'
        
        output_path = None
        preview_only = False
        
        if output_choice == '2':
            output_path = input(f"{Fore.GREEN}→{Style.RESET_ALL} Output file path (or directory): ").strip().strip('"')
            if output_path:
                output_path = Path(output_path)
                # If user entered a directory, we'll append the original filename later
                if output_path.exists() and output_path.is_dir():
                    # We'll handle this after decoding when we have the metadata filename
                    output_path = str(output_path)  # Keep as directory for now
                else:
                    # It's a file path - ensure parent directory exists
                    output_path.parent.mkdir(parents=True, exist_ok=True)
                    output_path = str(output_path)
        elif output_choice == '3':
            preview_only = True
            # Create temp file for preview
            import tempfile
            output_path = tempfile.mktemp(suffix='.tmp')
        # else option 1: output_path stays None, decoder will use metadata filename
        
        # Decode
        print(f"\n{Fore.YELLOW}Decoding...{Style.RESET_ALL}")
        stats = decoder.decode_file(input_path, output_path=output_path, show_progress=True)
        
        # Print results
        print(f"\n{Fore.GREEN}✓ Decoding complete!{Style.RESET_ALL}\n")
        
        if not preview_only:
            print(f"  Output file:     {stats['output_file']}")
        
        print(f"  Bytes decoded:   {stats['bytes_decoded']:,}")
        print(f"  Frames:          {stats['num_frames']}")
        print(f"  Success rate:    {stats['decode_success_rate']:.1f}%")
        if stats['original_filename']:
            print(f"  Original name:   {stats['original_filename']}")
        
        # Try to display as text (only if it's text data)
        is_text = False
        try:
            text = stats['data'].decode('utf-8')
            is_text = True
            print(f"\n{Fore.CYAN}═══ DECODED TEXT ═══{Style.RESET_ALL}\n")
            print(text[:500])  # First 500 chars
            if len(text) > 500:
                print(f"\n{Fore.YELLOW}... ({len(text)} total characters){Style.RESET_ALL}")
            
            # Offer to copy to clipboard
            copy_choice = input(f"\n{Fore.GREEN}→{Style.RESET_ALL} Copy to clipboard? (y/n): ").strip().lower()
            if copy_choice == 'y':
                pyperclip.copy(text)
                print(f"{Fore.GREEN}✓ Copied to clipboard!{Style.RESET_ALL}")
                
        except UnicodeDecodeError:
            # Binary file (image, PDF, etc.)
            print(f"\n{Fore.CYAN}═══ BINARY FILE DETECTED ═══{Style.RESET_ALL}")
            print(f"\n{Fore.YELLOW}This appears to be a binary file (image/PDF/etc), not text.{Style.RESET_ALL}")
            
            if not preview_only:
                print(f"  File saved to: {Fore.GREEN}{stats['output_file']}{Style.RESET_ALL}")
                print(f"  Size: {stats['bytes_decoded']:,} bytes")
                
                # Offer to open the file
                open_choice = input(f"\n{Fore.GREEN}→{Style.RESET_ALL} Open file with default application? (y/n): ").strip().lower()
                if open_choice == 'y':
                    import subprocess
                    import os
                    if os.name == 'nt':  # Windows
                        os.startfile(stats['output_file'])
                    else:  # macOS/Linux
                        subprocess.run(['open' if sys.platform == 'darwin' else 'xdg-open', stats['output_file']])
                    print(f"{Fore.GREEN}✓ Opening file...{Style.RESET_ALL}")
        
        # Clean up temp file if preview only
        if preview_only and output_path and Path(output_path).exists():
            Path(output_path).unlink()
        
    except Exception as e:
        print(f"\n{Fore.RED}✗ Error: {e}{Style.RESET_ALL}")
        logging.exception("Decoding error")


def test_device_menu():
    """Test audio device (Phase 1)."""
    print(f"\n{Fore.CYAN}═══ TEST AUDIO DEVICE (PHASE 1) ═══{Style.RESET_ALL}\n")
    
    decoder = LiveDecoder()
    devices = decoder.list_devices()
    
    print(f"{Fore.YELLOW}Available audio input devices:{Style.RESET_ALL}\n")
    for dev in devices:
        print(f"  {Fore.GREEN}[{dev['index']}]{Style.RESET_ALL} {dev['name']}")
        print(f"      Channels: {dev['channels']}, Sample rate: {dev['sample_rate']:.0f} Hz\n")
    
    device_input = input(f"{Fore.GREEN}→{Style.RESET_ALL} Select device index: ").strip()
    if not device_input:
        return
    
    device_index = int(device_input)
    
    print(f"\n{Fore.YELLOW}Testing device for 5 seconds...{Style.RESET_ALL}")
    print(f"{Fore.CYAN}Play some audio now (music, talk, or your encoded WAV file){Style.RESET_ALL}\n")
    
    def on_level(peak, rms, elapsed):
        # Draw visual bar
        bar_width = 30
        peak_bar = '█' * int(peak * bar_width) + '░' * (bar_width - int(peak * bar_width))
        rms_bar = '█' * int(rms * bar_width) + '░' * (bar_width - int(rms * bar_width))
        
        print(f"\r{Fore.GREEN}Peak:{Style.RESET_ALL} {peak_bar} {peak:.3f}  "
              f"{Fore.YELLOW}RMS:{Style.RESET_ALL} {rms_bar} {rms:.3f}  "
              f"{Fore.CYAN}[{elapsed:.1f}s]{Style.RESET_ALL}", end='', flush=True)
    
    try:
        stats = decoder.test_device(device_index, duration=5.0, on_level_update=on_level)
        
        print(f"\n\n{Fore.GREEN}✓ Test complete!{Style.RESET_ALL}\n")
        print(f"{Fore.YELLOW}Statistics:{Style.RESET_ALL}")
        print(f"  Peak (max):  {stats['peak_max']:.4f}")
        print(f"  Peak (avg):  {stats['peak_avg']:.4f}")
        print(f"  RMS (max):   {stats['rms_max']:.4f}")
        print(f"  RMS (avg):   {stats['rms_avg']:.4f}")
        
        if stats['peak_max'] > 0.01:
            print(f"\n{Fore.GREEN}✓ Device is working! Audio detected.{Style.RESET_ALL}")
        else:
            print(f"\n{Fore.RED}✗ Very low audio levels. Check:{Style.RESET_ALL}")
            print(f"  - Is the device enabled?")
            print(f"  - Is audio actually playing?")
            print(f"  - Try increasing volume")
    
    except Exception as e:
        print(f"\n{Fore.RED}✗ Test failed: {e}{Style.RESET_ALL}")


def live_decode_menu():
    """Live decode from microphone (All 4 Phases)."""
    print(f"\n{Fore.CYAN}═══ LIVE DECODE: MICROPHONE → TEXT ═══{Style.RESET_ALL}\n")
    
    decoder = LiveDecoder()
    devices = decoder.list_devices()
    
    print(f"{Fore.YELLOW}Available devices:{Style.RESET_ALL}\n")
    
    # Show devices with clear indication of Stereo Mix
    stereo_mix_found = False
    for dev in devices:
        if 'stereo mix' in dev['name'].lower():
            print(f"★ {Fore.GREEN}[{dev['index']}]{Style.RESET_ALL} {dev['name']} {Fore.CYAN}← RECOMMENDED for decoding!{Style.RESET_ALL}")
            stereo_mix_found = True
        else:
            print(f"  {Fore.GREEN}[{dev['index']}]{Style.RESET_ALL} {dev['name']}")
    
    if stereo_mix_found:
        print(f"\n{Fore.YELLOW}💡 Use Stereo Mix (★) to capture system audio playback!{Style.RESET_ALL}")
    else:
        print(f"\n{Fore.RED}⚠ Warning: Stereo Mix not found. You may need to enable it in Windows Sound settings.{Style.RESET_ALL}")
    
    device_input = input(f"\n{Fore.GREEN}→{Style.RESET_ALL} Device index: ").strip()
    device_index = int(device_input) if device_input else None
    
    print(f"\n{Fore.GREEN}Starting live decoder...{Style.RESET_ALL}")
    print(f"{Fore.CYAN}Play your encoded WAV file now!{Style.RESET_ALL}")
    print(f"{Fore.YELLOW}Press Ctrl+C to stop{Style.RESET_ALL}\n")
    
    # Status tracking
    last_level_update = [0]
    signal_detected = [False]
    
    def on_status(status):
        status_type = status.get('type')
        
        if status_type == 'audio_level':
            # Update level display every 0.5s
            import time
            now = time.time()
            if now - last_level_update[0] > 0.5:
                last_level_update[0] = now
                peak = status['peak']
                rms = status['rms']
                bar = '█' * int(peak * 20) + '░' * (20 - int(peak * 20))
                print(f"\r{Fore.CYAN}Audio:{Style.RESET_ALL} {bar} {peak:.3f}", end='', flush=True)
        
        elif status_type == 'signal_detection':
            if status['is_signal'] and not signal_detected[0]:
                signal_detected[0] = True
                print(f"\n{Fore.GREEN}✓ Encoded signal detected!{Style.RESET_ALL} "
                      f"Peak: {status['peak_freq']:.1f} Hz, "
                      f"In-range: {status['in_range_ratio']:.1%}")
                print(f"{Fore.YELLOW}Decoding...{Style.RESET_ALL}\n")
        
        elif status_type == 'byte_decoded':
            total = status['total_bytes']
            if total % 10 == 0:
                print(f"\r{Fore.GREEN}Bytes: {total}{Style.RESET_ALL}", end='', flush=True)
            if total % 50 == 0:
                print()  # New line every 50 bytes
    
    def on_byte(byte_val, freq, mag):
        pass  # Handled in on_status
    
    try:
        decoder.start_recording(device_index, on_status, on_byte)
    except KeyboardInterrupt:
        print(f"\n\n{Fore.YELLOW}Stopped by user{Style.RESET_ALL}")
    
    # Phase 3: Show raw bytes
    raw_bytes = decoder.get_raw_bytes()
    print(f"\n\n{Fore.CYAN}═══ PHASE 3: RAW BYTES ({len(raw_bytes)} bytes) ═══{Style.RESET_ALL}\n")
    
    if len(raw_bytes) > 0:
        # Show hex dump (first 256 bytes)
        hex_dump = decoder.get_hex_dump()
        lines = hex_dump.split('\n')[:16]  # First 16 lines
        print('\n'.join(lines))
        if len(lines) < len(hex_dump.split('\n')):
            print(f"... ({len(raw_bytes)} bytes total)")
    else:
        print(f"{Fore.RED}No bytes decoded{Style.RESET_ALL}")
        return
    
    # Phase 4: Parse protocol
    print(f"\n{Fore.CYAN}═══ PHASE 4: PROTOCOL PARSING ═══{Style.RESET_ALL}\n")
    
    result = decoder.parse_protocol()
    
    if result['success']:
        print(f"{Fore.GREEN}✓ Protocol parsed successfully!{Style.RESET_ALL}\n")
        
        if result['header']:
            h = result['header']
            print(f"{Fore.YELLOW}Header:{Style.RESET_ALL}")
            print(f"  Filename:   {h['filename']}")
            print(f"  Size:       {h['original_size']} bytes")
            print(f"  Compressed: {h['compressed']}")
        
        print(f"\n{Fore.YELLOW}Frames:{Style.RESET_ALL}")
        print(f"  Found:  {result['frames_found']}")
        print(f"  Valid:  {result['frames_valid']}")
        
        text = result['text']
        if text:
            print(f"\n{Fore.CYAN}═══ DECODED TEXT ═══{Style.RESET_ALL}\n")
            print(text)
            
            # Options
            print(f"\n{Fore.YELLOW}Save decoded text?{Style.RESET_ALL}")
            save = input("Enter filename (or press Enter to skip): ").strip()
            if save:
                with open(save, 'w', encoding='utf-8') as f:
                    f.write(text)
                print(f"{Fore.GREEN}✓ Saved to {save}{Style.RESET_ALL}")
    else:
        print(f"{Fore.RED}✗ Protocol parsing failed{Style.RESET_ALL}\n")
        for error in result['errors']:
            print(f"  - {error}")
        
        # Offer to save raw bytes
        print(f"\n{Fore.YELLOW}Save raw bytes for debugging?{Style.RESET_ALL}")
        save = input("Enter filename (or press Enter to skip): ").strip()
        if save:
            with open(save, 'wb') as f:
                f.write(raw_bytes)
            print(f"{Fore.GREEN}✓ Saved {len(raw_bytes)} bytes to {save}{Style.RESET_ALL}")


def system_info():
    """Display system information."""
    print(f"\n{Fore.CYAN}═══ SYSTEM INFORMATION ═══{Style.RESET_ALL}\n")
    
    print(f"{Fore.YELLOW}Signal Parameters:{Style.RESET_ALL}")
    print(f"  Sample rate:      {config.get('signal', 'sample_rate')} Hz")
    print(f"  Base frequency:   {config.get('signal', 'base_frequency')} Hz")
    print(f"  Frequency step:   {config.get('signal', 'frequency_step')} Hz")
    print(f"  Symbol duration:  {config.get('signal', 'symbol_duration')*1000:.1f} ms")
    
    max_freq = config.get('signal', 'base_frequency') + (255 * config.get('signal', 'frequency_step'))
    print(f"  Frequency range:  {config.get('signal', 'base_frequency')}-{max_freq} Hz")
    
    print(f"\n{Fore.YELLOW}Performance:{Style.RESET_ALL}")
    symbols_per_sec = 1.0 / config.get('signal', 'symbol_duration')
    print(f"  Symbols/sec:      {symbols_per_sec:.1f}")
    print(f"  Data rate:        {symbols_per_sec:.1f} bytes/sec ({symbols_per_sec*8:.0f} bits/sec)")
    print(f"  1 KB encoding:    ~{1024/symbols_per_sec:.1f} seconds")
    print(f"  1 MB encoding:    ~{(1024*1024)/symbols_per_sec/60:.1f} minutes")
    
    print(f"\n{Fore.YELLOW}Features:{Style.RESET_ALL}")
    print(f"  Compression:      {'Enabled' if config.get('files', 'compression') else 'Disabled'}")
    print(f"  CRC Validation:   {'Enabled' if config.get('framing', 'enable_crc') else 'Disabled'}")
    print(f"  Metadata:         {'Enabled' if config.get('files', 'add_metadata') else 'Disabled'}")


def capacity_calculator():
    """Calculate encoding capacity and time."""
    print(f"\n{Fore.CYAN}═══ CAPACITY CALCULATOR ═══{Style.RESET_ALL}\n")
    
    encoder = AudioEncoder()
    info = encoder.get_capacity_info()
    
    print(f"{Fore.YELLOW}Data Rate:{Style.RESET_ALL}")
    print(f"  {info['bytes_per_second']:.1f} bytes/sec")
    print(f"  {info['bits_per_second']:.0f} bits/sec")
    
    print(f"\n{Fore.YELLOW}Encoding Time:{Style.RESET_ALL}")
    print(f"  1 KB:  {info['1kb_encoding_time_sec']:.1f} seconds")
    print(f"  1 MB:  {info['1mb_encoding_time_sec']/60:.1f} minutes")
    
    # Custom calculation
    size_input = input(f"\n{Fore.GREEN}→{Style.RESET_ALL} Calculate for custom size (KB) [optional]: ").strip()
    
    if size_input:
        try:
            size_kb = float(size_input)
            size_bytes = size_kb * 1024
            time_sec = size_bytes / info['bytes_per_second']
            
            print(f"\n{Fore.CYAN}Result:{Style.RESET_ALL}")
            print(f"  {size_kb} KB → {time_sec:.1f} seconds ({time_sec/60:.2f} minutes)")
            print(f"  Audio duration: {time_sec:.1f} seconds")
        except ValueError:
            print(f"{Fore.RED}✗ Invalid input{Style.RESET_ALL}")


def main():
    """Main application loop."""
    # Setup
    log_file = setup_logging()
    
    # Banner
    print_banner()
    
    print(f"{Fore.WHITE}Log file: {log_file}{Style.RESET_ALL}")
    print(f"{Fore.WHITE}Config:   {Path(__file__).parent / 'config.yaml'}{Style.RESET_ALL}\n")
    
    # Main loop
    while True:
        print_menu()
        
        choice = input(f"{Fore.GREEN}→{Style.RESET_ALL} Select option: ").strip()
        
        if choice == '1':
            encode_menu()
        elif choice == '2':
            decode_menu()
        elif choice == '3':
            live_decode_menu()
        elif choice == '4':
            test_device_menu()
        elif choice == '5':
            system_info()
        elif choice == '6':
            capacity_calculator()
        elif choice == '0':
            print(f"\n{Fore.CYAN}Goodbye! 👋{Style.RESET_ALL}\n")
            break
        else:
            print(f"{Fore.RED}✗ Invalid choice{Style.RESET_ALL}")
        
        input(f"\n{Fore.YELLOW}Press Enter to continue...{Style.RESET_ALL}")
        print("\n" * 2)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(f"\n\n{Fore.YELLOW}Interrupted by user{Style.RESET_ALL}")
    except Exception as e:
        print(f"\n{Fore.RED}Fatal error: {e}{Style.RESET_ALL}")
        logging.exception("Fatal error")
