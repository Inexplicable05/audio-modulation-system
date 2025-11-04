# Quick Setup Guide

## Prerequisites
- Python 3.8 or higher installed
- Internet connection (for downloading libraries)

## Installation (3 Simple Steps)

### Step 1: Open Terminal/PowerShell
- Press `Win + X` → Select "Terminal" or "PowerShell"

### Step 2: Navigate to this folder
```powershell
cd "path\to\audio-modulation-system"
```
Replace `path\to\audio-modulation-system` with the actual folder path

### Step 3: Install dependencies
```powershell
pip install -r requirements.txt
```

This installs:
- numpy (numerical computing)
- scipy (signal processing)
- sounddevice (audio recording)
- soundfile (WAV file handling)
- PyYAML (configuration)
- tqdm (progress bars)
- reedsolo (error correction)

### Step 4: Run the program
```powershell
python main.py
```

---

## Troubleshooting

### "pip is not recognized"
Python not in PATH. Try:
```powershell
python -m pip install -r requirements.txt
```

### "Python is not recognized"
Install Python from: https://www.python.org/downloads/
- Make sure to check "Add Python to PATH" during installation

### Permission denied
Run as administrator or use:
```powershell
pip install --user -r requirements.txt
```

---

## Done!
You should see the interactive menu. Try encoding a message!
