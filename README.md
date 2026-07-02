# PDF Study Agent

A local, Hermes-independent PDF study agent for Windows + Ollama.

## Run locally
```bash
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
pip install -e .
pdf-study
```

## Notes
- Default PDF path is under `Downloads/`
- Default model: `dolphin-llama3:8b`
- Bookmarks and notes live under `data/`
- Exports are written to `data/exports/`
