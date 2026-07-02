from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Optional

import requests
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.status import Status

from .config import get, set

console = Console()

DEFAULT_SYSTEM = (
    "You are a concise study tutor. Explain clearly, highlight key ideas, "
    "define important concepts, and add short examples when useful."
)

PROMPTS = {
    "explain": {
        "label": "Explain",
        "system": DEFAULT_SYSTEM,
        "template": (
            "Explain the following page content clearly:\n"
            "- key ideas\n"
            "- important concepts\n\n"
            "Content:\n{content}"
        ),
    },
    "summarize": {
        "label": "Summarize",
        "system": DEFAULT_SYSTEM,
        "template": (
            "Summarize this page into bullet points, keep it short:\n\n{content}"
        ),
    },
    "quiz": {
        "label": "Quiz",
        "system": DEFAULT_SYSTEM,
        "template": (
            "Create 3 short quiz questions and answers from this content:\n\n{content}"
        ),
    },
    "examples": {
        "label": "Examples",
        "system": DEFAULT_SYSTEM,
        "template": (
            "Give 2 real-world marketing examples for the main concepts in this content:\n\n{content}"
        ),
    },
}


class LLMClient:
    def __init__(
        self,
        url: Optional[str] = None,
        model: Optional[str] = None,
        timeout: int = 600,
    ) -> None:
        self.url = url or get("ollama_url") or "http://localhost:11434/api/generate"
        self.model = model or get("default_model") or "dolphin-llama3:8b"
        self.timeout = timeout

    def ask(self, prompt: str, system: Optional[str] = None) -> str:
        payload = {
            "model": self.model,
            "prompt": prompt,
            "system": system or DEFAULT_SYSTEM,
            "stream": False,
        }
        with Status("[bold cyan]Thinking...", console=console):
            try:
                r = requests.post(self.url, json=payload, timeout=self.timeout)
                r.raise_for_status()
                data = r.json()
                return data.get("response", "").strip()
            except requests.exceptions.ConnectionError as exc:
                console.print(f"[red]Cannot reach Ollama at {self.url}[/red]")
                raise SystemExit(1) from exc
            except requests.exceptions.RequestException as exc:
                console.print(f"[red]LLM request failed: {exc}[/red]")
                raise SystemExit(1) from exc

    def explain(self, content: str) -> str:
        return self.ask(PROMPTS["explain"]["template"].format(content=content))

    def summarize(self, content: str) -> str:
        return self.ask(PROMPTS["summarize"]["template"].format(content=content))

    def quiz(self, content: str) -> str:
        return self.ask(PROMPTS["quiz"]["template"].format(content=content))

    def examples(self, content: str) -> str:
        return self.ask(PROMPTS["examples"]["template"].format(content=content))

    def set_model(self, model: str) -> None:
        self.model = model
        set("default_model", model)
        console.print(f"[green]Model switched to:[/green] {model}")

    def available(self) -> bool:
        try:
            r = requests.get(self.url.replace("/generate", "/tags"), timeout=5)
            return r.status_code == 200
        except Exception:
            return False

    def models(self) -> list[str]:
        try:
            r = requests.get(self.url.replace("/generate", "/tags"), timeout=10)
            if r.status_code == 200:
                data = r.json()
                return [m.get("name", "") for m in data.get("models", []) if m.get("name")]
        except Exception:
            pass
        return []


class BookmarkStore:
    def __init__(self, workspace: Path) -> None:
        self.path = workspace / "bookmarks.json"
        self.data = self._load()

    def _load(self) -> dict:
        if self.path.exists():
            try:
                return json.loads(self.path.read_text(encoding="utf-8"))
            except Exception:
                return {}
        return {}

    def _save(self) -> None:
        self.path.write_text(json.dumps(self.data, indent=2), encoding="utf-8")

    def add(self, page: int, label: str = "") -> None:
        key = str(page)
        self.data[key] = {"page": page, "label": label or f"p{page}", "ts": time.time()}
        self._save()

    def remove(self, page: int) -> bool:
        key = str(page)
        exists = key in self.data
        self.data.pop(key, None)
        if exists:
            self._save()
        return exists

    def list(self) -> list[dict]:
        return [self.data[k] for k in sorted(self.data, key=int)]


class NoteStore:
    def __init__(self, workspace: Path) -> None:
        self.path = workspace / "notes.jsonl"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._index = self._index()

    def _index(self) -> dict[int, str]:
        idx: dict[int, str] = {}
        if self.path.exists():
            try:
                for line in self.path.read_text(encoding="utf-8").splitlines():
                    obj = json.loads(line)
                    idx[int(obj["page"])] = obj["id"]
            except Exception:
                pass
        return idx

    def add(self, page: int, text: str) -> str:
        note_id = f"note_{page}_{int(time.time())}"
        obj = {"id": note_id, "page": page, "text": text, "ts": time.time()}
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(obj, ensure_ascii=False) + "\n")
        self._index[page] = note_id
        return note_id

    def get(self, page: int) -> list[dict]:
        out: list[dict] = []
        if self.path.exists():
            try:
                for line in self.path.read_text(encoding="utf-8").splitlines():
                    obj = json.loads(line)
                    if int(obj["page"]) == page:
                        out.append(obj)
            except Exception:
                pass
        return out

    def all_notes(self) -> list[dict]:
        out: list[dict] = []
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                try:
                    out.append(json.loads(line))
                except Exception:
                    pass
        return sorted(out, key=lambda x: (x["page"], x["ts"]))


class Workspace:
    def __init__(self, base: Optional[Path] = None) -> None:
        self.base = base or Path("data")
        if base is None:
            try:
                candidate = Path(".")
                overrides = [
                    p for p in candidate.glob("*.pdf")
                    if p.is_file() and p.suffix.lower() == ".pdf"
                ]
                if overrides:
                    self.base = Path("data") / overrides[0].stem
            except Exception:
                pass
        self.base.mkdir(parents=True, exist_ok=True)
        self.exports = self.base / "exports"
        self.exports.mkdir(exist_ok=True)
        self.bookmarks = BookmarkStore(self.base)
        self.notes = NoteStore(self.base)
        self.source_pdf = self.base / "source.pdf"

    def export_markdown(self, notes_only: bool = True) -> Path:
        items: list[dict] = (
            self.notes.all_notes() if notes_only else self.notes.all_notes()
        )
        lines = [f"# Study Notes - {self.base.name}\n"]
        current_page = None
        for item in items:
            p = int(item["page"])
            if p != current_page:
                current_page = p
                lines.append(f"## Page {p}\n")
            lines.append(f"- {item['text']}\n")
        out = self.exports / "notes_export.md"
        out.write_text("\n".join(lines), encoding="utf-8")
        return out
