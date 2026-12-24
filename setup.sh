#!/usr/bin/env bash
# Sets Winter up on a new PC (Ubuntu, Linux Mint, or Ubuntu inside Windows).   bash setup.sh
# Run it as often as you want: what's done already is skipped. It never touches your chats or her memory.
cd "$(dirname "$0")" || exit 1
say() { printf '\n%s\n' "$1"; }
todo=()

say "1 of 5  Python"
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
  echo "🛑 Winter needs Python 3.10 or newer. Run this, then start setup.sh again:"; echo "   sudo apt update && sudo apt install -y python3 python3-venv python3-pip"; exit 1
fi
if [ ! -x venv/bin/python ]; then
  rm -rf venv
  python3 -m venv venv || { echo "🛑 Run this, then start setup.sh again:"; echo "   sudo apt update && sudo apt install -y python3-venv python3-pip"; rm -rf venv; exit 1; }
fi
echo "✅ $(venv/bin/python --version)"

say "2 of 5  Packages (the first time it's a few GB)"
venv/bin/python -m pip install -q --disable-pip-version-check -r requirements.txt -r requirements-engine.txt || { echo "🛑 That didn't work. Check your internet and your free disk space (10 GB), then start setup.sh again."; exit 1; }
echo "✅ installed"

model=$(venv/bin/python -c 'import json; print(json.load(open("config.json"))["model_name"])')
say "3 of 5  Ollama, with $model"
if ! command -v ollama >/dev/null; then
  todo+=("Install Ollama:   curl -fsSL https://ollama.com/install.sh | sh" "Then get Qwen:    ollama pull $model")
  echo "⏭️  Ollama isn't here yet, see the end"
elif ! ollama list >/dev/null 2>&1; then
  todo+=("Start Ollama in another window:   ollama serve" "Then get Qwen:                    ollama pull $model")
  echo "⏭️  Ollama isn't running, see the end"
elif ollama list | grep -q "^$model"; then echo "✅ $model is here"
else ollama pull "$model" || todo+=("Get Qwen:   ollama pull $model"); fi

say "4 of 5  The two small models that read your messages (about 2.5 GB, only once)"
WINTER_ALLOW_DOWNLOAD=1 venv/bin/python - <<'P' && echo "✅ both are here" || { todo+=("Get the two small models: start setup.sh again when huggingface.co works"); echo "⏭️  that didn't work, see the end"; }
import json, sys
try:
    from core.embedder import Embedder
    from test_stack.brain.prefrontal import Reranker
    Embedder(json.load(open("config.json"))["embedding_model"]); Reranker()
except Exception as e:
    sys.exit(f"   {type(e).__name__}: {str(e).splitlines()[0][:150] if str(e) else ''}")
P

say "5 of 5  Your data"
if [ -d storage/evidence.lance ] && [ -f test_stack/brain_data/addresses.db ]; then
  echo "✅ her memory is here"
  if [ -f from_backup/where.json ]; then venv/bin/python backup.py --restore; fi
else
  todo+=("Give her your messages: CONTEXT.md, part 2")
  echo "⏭️  she has no messages yet, see the end"
fi

if [ ${#todo[@]} -eq 0 ]; then
  say "✅ Everything is ready. Test it:   source venv/bin/activate && python checks/check_all.py"
else
  say "Still to do, in this order:"
  for x in "${todo[@]}"; do echo "  • $x"; done
fi
