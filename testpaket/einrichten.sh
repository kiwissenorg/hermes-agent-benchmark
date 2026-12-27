#!/usr/bin/env bash
# Richtet einen gemieteten Linux-Rechner (Ubuntu/Debian, root) für den Benchmark ein.
# Aufruf: bash einrichten.sh qwen3.5:9b
set -euo pipefail
MODELL="${1:-qwen3.5:9b}"
[ "$(uname)" = Linux ] || { echo "Dieses Skript ist nur für gemietete Linux-Rechner gedacht."; exit 1; }
[ "$(id -u)" = 0 ] || { echo "Bitte als root ausführen."; exit 1; }
cd "$(dirname "$0")"

echo "1/4 Hilfsprogramme"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq curl git zstd ca-certificates python3 poppler-utils tesseract-ocr tesseract-ocr-deu procps pciutils >/dev/null

echo "2/4 Ollama"
command -v ollama >/dev/null || curl -fsSL https://ollama.com/install.sh | sh
# Auf RunPod liegt das große Laufwerk unter /workspace
if [ -d /workspace ]; then export OLLAMA_MODELS=/workspace/ollama; fi
export OLLAMA_CONTEXT_LENGTH=65536 OLLAMA_KEEP_ALIVE=2h OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1
if pgrep -x ollama >/dev/null; then pkill -x ollama || true; sleep 3; fi
nohup ollama serve >/tmp/ollama.log 2>&1 &
for _ in $(seq 60); do curl -fs http://127.0.0.1:11434/api/version >/dev/null && break; sleep 1; done
curl -fs http://127.0.0.1:11434/api/version >/dev/null || { echo "Ollama startet nicht:"; tail -20 /tmp/ollama.log; exit 1; }

echo "3/4 Hermes Agent"
export PATH="$HOME/.local/bin:/usr/local/bin:$PATH"
command -v hermes >/dev/null || curl -fsSL https://hermesagent.com/install.sh | bash -s -- --non-interactive --skip-browser --skip-computer-use --no-gateway-service
command -v hermes >/dev/null || { echo "Hermes wurde nicht gefunden. Bitte die Meldungen oben prüfen."; exit 1; }

echo "4/4 Modell $MODELL laden"
ollama pull "$MODELL"

echo
echo "Fertig. Weiter mit:"
echo "  export PATH=\"\$HOME/.local/bin:\$PATH\""
echo "  python3 test.py --modell $MODELL --herkunft gemietet --probe"
