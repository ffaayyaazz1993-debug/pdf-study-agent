from __future__ import annotations

from typing import Optional

from rich.panel import Panel
from rich import print as rprint

from pdf_study_agent.llm_study import Workspace, LLMClient, PROMPTS, BookmarkStore, NoteStore
from pdf_study_agent.pdf_reader import PDFReader


class StudyMode:
    def __init__(self, reader: PDFReader, workspace: Workspace, client: LLMClient) -> None:
        self.reader = reader
        self.workspace = workspace
        self.client = client

    def page_content(self, page_num: int) -> str:
        txt = self.reader.text(page_num)
        if not txt:
            print(f"\nPage {page_num} is empty or unreadable.")
            return ""
        return txt

    def render_preview(self, page_num: int, text: str) -> None:
        prefix = text[:300]
        if len(text) > 300:
            prefix += "..."
        rprint(Panel(prefix, title=f"Page {page_num} preview", border_style="cyan"))

    def run_explainer(self, page_num: int) -> None:
        text = self.page_content(page_num)
        if not text:
            return
        self.render_preview(page_num, text)
        mode_keys = list(PROMPTS.keys())
        for idx, key in enumerate(mode_keys, 1):
            print(f"  {idx}. {PROMPTS[key]['label']}")
        from rich.prompt import Prompt
        choice = Prompt.ask(
            "Choose mode",
            choices=[str(i) for i in range(1, len(mode_keys) + 1)],
            default="1",
            show_default=False,
        )
        key = mode_keys[int(choice) - 1]
        system = PROMPTS[key]["system"]
        template = PROMPTS[key]["template"]
        prompt = template.format(content=text)
        out = self.client.ask(prompt, system=system)
        print()
        print(out)
        print()

    def rerun(self, page_num: int) -> None:
        self.run_explainer(page_num)

    def add_bookmark(self, page_num: int) -> None:
        from rich.prompt import Prompt
        label = Prompt.ask("Bookmark label", default=f"page {page_num}")
        self.workspace.bookmarks.add(page_num, label)
        print(f"Bookmarked page {page_num}")

    def remove_bookmark(self, page_num: int) -> None:
        existed = self.workspace.bookmarks.remove(page_num)
        print(
            f"Removed bookmark for page {page_num}"
            if existed
            else "No bookmark on this page"
        )

    def list_bookmarks(self) -> None:
        items = self.workspace.bookmarks.list()
        if not items:
            print("No bookmarks yet.")
            return
        print("Bookmarks:")
        for b in items:
            print(f"  p{b['page']}: {b['label']}")

    def add_note(self, page_num: int) -> None:
        from rich.prompt import Prompt
        text = Prompt.ask("Note text")
        note_id = self.workspace.notes.add(page_num, text)
        print(f"Saved note: {note_id}")

    def show_notes(self, page_num: int) -> None:
        notes = self.workspace.notes.get(page_num)
        if not notes:
            print("No notes for this page.")
            return
        for n in notes:
            print(f"- {n['text']}")

    def export_notes(self) -> str:
        path = self.workspace.export_markdown(notes_only=True)
        print(f"Exported notes to: {path}")
        return str(path)

    def export_conversations(self) -> str:
        from pdf_study_agent.llm_study import Path as _Path
        out = self.workspace.exports / "conversation_log.md"
        out.write_text("# Conversations\n_(no conversation logging yet)_\n", encoding="utf-8")
        print(f"Exported conversation stub to: {out}")
        return str(out)
