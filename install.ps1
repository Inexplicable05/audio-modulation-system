# Installation & Setup Script
# Audio Modulation System

Write-Host ""
Write-Host "╔════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║   Audio Modulation System - Installation      ║" -ForegroundColor Cyan
Write-Host "╚════════════════════════════════════════════════╝" -ForegroundColor Cyan
Write-Host ""

# Check Python
Write-Host "Checking Python installation..." -ForegroundColor Yellow
$pythonVersion = python --version 2>&1
if ($LASTEXITCODE -eq 0) {
    Write-Host "✓ Found: $pythonVersion" -ForegroundColor Green
} else {
    Write-Host "✗ Python not found! Please install Python 3.8+" -ForegroundColor Red
    exit 1
}

# Check pip
Write-Host "Checking pip..." -ForegroundColor Yellow
$pipVersion = pip --version 2>&1
if ($LASTEXITCODE -eq 0) {
    Write-Host "✓ Found: $pipVersion" -ForegroundColor Green
} else {
    Write-Host "✗ pip not found!" -ForegroundColor Red
    exit 1
}

# Install dependencies
Write-Host ""
Write-Host "Installing dependencies from requirements.txt..." -ForegroundColor Yellow
pip install -r requirements.txt

if ($LASTEXITCODE -eq 0) {
    Write-Host "✓ All dependencies installed successfully!" -ForegroundColor Green
} else {
    Write-Host "✗ Some dependencies failed to install" -ForegroundColor Red
    Write-Host "Try manually: pip install -r requirements.txt" -ForegroundColor Yellow
}

# Create output directory
Write-Host ""
Write-Host "Creating output directory..." -ForegroundColor Yellow
New-Item -ItemType Directory -Force -Path "output" | Out-Null
Write-Host "✓ Output directory created" -ForegroundColor Green

# Test imports
Write-Host ""
Write-Host "Testing imports..." -ForegroundColor Yellow
python -c "import numpy; import scipy; import sounddevice; import soundfile; print('✓ Core libraries OK')"

if ($LASTEXITCODE -eq 0) {
    Write-Host "✓ All imports successful!" -ForegroundColor Green
} else {
    Write-Host "⚠ Some imports failed - check error messages above" -ForegroundColor Yellow
}

# Summary
Write-Host ""
Write-Host "╔════════════════════════════════════════════════╗" -ForegroundColor Green
Write-Host "║           Installation Complete! 🎉            ║" -ForegroundColor Green
Write-Host "╚════════════════════════════════════════════════╝" -ForegroundColor Green
Write-Host ""
Write-Host "To start the application, run:" -ForegroundColor Cyan
Write-Host "  python main.py" -ForegroundColor White
Write-Host ""
Write-Host "Quick start guide: QUICKSTART.md" -ForegroundColor Cyan
Write-Host "Full documentation: README.md" -ForegroundColor Cyan
Write-Host ""
