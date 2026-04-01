#!/bin/bash
# ─────────────────────────────────────────────
# LLM Service Entrypoint
# Starts llama-server with Qwen3-1.7B model
# ─────────────────────────────────────────────

set -e

MODEL_PATH="/models/Qwen3-1.7B-Q8_0.gguf"

# Verify model file exists
if [ ! -f "$MODEL_PATH" ]; then
    echo "ERROR: Model file not found at $MODEL_PATH"
    echo "Please run 'bash llm/download_model.sh' before starting the services."
    exit 1
fi

echo "Starting llama-server with Qwen3-1.7B..."
echo "Model: $MODEL_PATH"
echo "Model size: $(du -h "$MODEL_PATH" | cut -f1)"

exec llama-server \
    -m "$MODEL_PATH" \
    --jinja \
    -c 2048 \
    -n 512 \
    --threads 4 \
    --threads-batch 4 \
    -b 512 \
    --mlock \
    --keep -1 \
    -fa \
    --cache-type-k q8_0 \
    --cache-type-v q8_0 \
    --temp 0.1 \
    --top-k 20 \
    --top-p 0.95 \
    --host 0.0.0.0 \
    --port 8080
