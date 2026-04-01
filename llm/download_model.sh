#!/bin/bash
# ─────────────────────────────────────────────
# Download Qwen3-0.6B GGUF Model
#
# This script downloads the quantized Qwen3-0.6B model
# from Hugging Face. Run this BEFORE 'docker compose up'.
#
# Usage:
#   bash llm/download_model.sh
#
# Requirements:
#   - curl (installed by default on most systems)
#   - ~700 MB free disk space
# ─────────────────────────────────────────────

set -e

MODEL_DIR="./models"
MODEL_FILE="Qwen3-0.6B-Q8_0.gguf"
MODEL_PATH="$MODEL_DIR/$MODEL_FILE"
MODEL_URL="https://huggingface.co/Qwen/Qwen3-0.6B-GGUF/resolve/main/Qwen3-0.6B-Q8_0.gguf"
MIN_SIZE_BYTES=600000000  # ~600 MB — basic corruption check

# Portable file size function (works on Linux, macOS, and Git Bash/Windows)
get_file_size() {
    if [ -f "$1" ]; then
        wc -c < "$1" | tr -d '[:space:]'
    else
        echo "0"
    fi
}

echo "╔══════════════════════════════════════════════════╗"
echo "║  LocalDev AI — Model Download                   ║"
echo "║  Model: Qwen3-0.6B (Q8_0 quantization)         ║"
echo "║  Size:  ~700 MB                                 ║"
echo "╚══════════════════════════════════════════════════╝"
echo ""

# Check if model already exists
if [ -f "$MODEL_PATH" ]; then
    FILE_SIZE=$(get_file_size "$MODEL_PATH")

    if [ "$FILE_SIZE" -gt "$MIN_SIZE_BYTES" ] 2>/dev/null; then
        echo "✓ Model already exists: $MODEL_PATH"
        echo "  Size: $((FILE_SIZE / 1048576)) MB"
        echo "  Skipping download."
        exit 0
    else
        echo "⚠ Model file exists but appears incomplete or corrupted."
        echo "  Expected: > 600 MB, Got: $((FILE_SIZE / 1048576)) MB"
        echo "  Re-downloading..."
        rm -f "$MODEL_PATH"
    fi
fi

# Create models directory
mkdir -p "$MODEL_DIR"

echo "Downloading $MODEL_FILE..."
echo "Source: $MODEL_URL"
echo ""

# Download with progress bar and follow redirects
if ! curl -L --progress-bar --fail -o "$MODEL_PATH" "$MODEL_URL"; then
    echo ""
    echo "✗ Download failed!"
    echo ""
    echo "  Possible causes:"
    echo "  1. Network connection issue — try again"
    echo "  2. Hugging Face may be temporarily unavailable"
    echo ""
    echo "  To download manually:"
    echo "    1. Visit: https://huggingface.co/Qwen/Qwen3-0.6B-GGUF"
    echo "    2. Download $MODEL_FILE"
    echo "    3. Place it at: $MODEL_PATH"
    rm -f "$MODEL_PATH"
    exit 1
fi

echo ""

# Verify file size
FILE_SIZE=$(get_file_size "$MODEL_PATH")

if [ "$FILE_SIZE" -lt "$MIN_SIZE_BYTES" ] 2>/dev/null; then
    echo "✗ Download appears corrupted!"
    echo "  Expected: > 600 MB"
    echo "  Got: $((FILE_SIZE / 1048576)) MB ($FILE_SIZE bytes)"
    echo ""
    echo "  Please delete $MODEL_PATH and try again."
    exit 1
fi

echo "╔══════════════════════════════════════════════════╗"
echo "║  ✓ Download complete!                           ║"
echo "╚══════════════════════════════════════════════════╝"
echo ""
echo "  File: $MODEL_PATH"
echo "  Size: $((FILE_SIZE / 1048576)) MB"
echo ""
echo "  You can now start the services:"
echo "    docker compose up"
echo ""
