from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

import PyPDF2


class PDFReader:
    def __init__(self, file_path: Path, max_chars: int = 1500) -> None:
        self.file_path = Path(file_path)
        self.max_chars = max_chars
        self.file = open(self.file_path, "rb")
        self.reader = PyPDF2.PdfReader(self.file)
        self.total_pages = len(self.reader.pages)

    def close(self) -> None:
        try:
            self.file.close()
        except Exception:
            pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False

    def text(self, page_num: int) -> str:
        text = self.reader.pages[page_num].extract_text() or ""
        return text[: self.max_chars]

    def page_numbers(self, limit: int = 20) -> list[str]:
        return [
            f"Chapter {i + 1}" if n == 0 else p
            for i, (n, p) in enumerate(
                sorted(
                    self._detect_chapters().items(),
                    key=lambda kv: kv[0],
                )
            )[:limit]
        ]

    def _detect_chapters(self) -> dict[int, str]:
        candidates: dict[int, str] = {}
        for i in range(min(self.total_pages, 80)):
            text = (self.text(i) or "").strip()
            first = text.splitlines()[0] if text else ""
            if re.match(r"(?i)^chapter\s+\d+", first):
                candidates[i] = first
        return candidates if candidates else {0: "Chapter 1"}
