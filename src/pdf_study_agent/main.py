from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

from rich.console import Console
from rich.prompt import Prompt
from rich.panel import Panel
from rich import print as rprint

from pdf_study_agent.pdf_reader import PDFReader
from pdf_study_agent.llm_study import Workspace, LLMClient, PROMPTS
from pdf_study_agent.reader_study import StudyMode


class PDFStudyApp:
    def __init__(self, pdf_path: Optional[Path] = None, base_dir: Path = Path(".")) -> None:
        self.pdf_path = pdf_path
        self.base_dir = base_dir
        self.workspace = Workspace(self.base_dir / "data" / (self._safe_name()))
        self.console = Console()
        self.page_num = 0
        self.running = True
        self.mode = "explain"

    def _safe_name(self) -> str:
        if self.pdf_path:
            return self.pdf_path.stem
        return "default"

    def init(self) -> None:
        if self.pdf_path:
            self.reader = PDFReader(self.pdf_path)
            self.workspace.source_pdf.parent.mkdir(parents=True, exist_ok=True)
            if Path(self.pdf_path).exists() and not self.workspace.source_pdf.exists():
                import shutil
                shutil.copy2(self.pdf_path, self.workspace.source_pdf)
        else:
            self.reader = PDFReader(self.workspace.source_pdf)
        self.total_pages = self.reader.total_pages
        self.client = LLMClient()
        self.study = StudyMode(self.reader, self.workspace, self.client)

        self.console.print(
            Panel.fit(
                f"PDF Study Agent\n"
                f"File: {self.reader.file_path.name}\n"
                f"Pages: {self.total_pages}\n"
                f"Model: {self.client.model}\n"
                f"Workspace: {self.workspace.base}",
                title="Ready",
                border_style="green",
            )
        )

    def help(self) -> None:
        self.console.print(
            Panel(
                "\n".join([
                    "next / prev                 : move pages",
                    "go <number>                : jump to page",
                    "read / read <number>       : view page",
                    "ask                         : explain current page",
                    "summarize / quiz / examples : alternate ask modes",
                    "bm add / bm remove / bm list : bookmark controls",
                    "note add / note show        : per-page notes",
                    "model list / model <name>   : switch local model",
                    "export notes / export conv   : write markdown exports",
                    "chapters                    : jump to chapter",
                    "help                        : show this",
                    "exit                        : quit"
                ]),
                title="Help",
                border_style="blue",
            )
        )

    def chapters(self) -> None:
        chapters = self.reader._detect_chapters()
        if not chapters:
            print("No chapter headings detected.")
            return
        print("Chapters:")
        for p, label in sorted(chapters.items()):
            print(f"  {p}: {label}")
        val = Prompt.ask("Go to", default=str(chapters[sorted(chapters)[0]]))
        try:
            self.page_num = int(val)
        except Exception:
            pass

    def switch_model(self, name_arg: Optional[str] = None) -> None:
        if not name_arg:
            models = self.client.models()
            if models:
                print("Available models:")
                for m in models:
                    print(f"  {m}")
            name_arg = Prompt.ask("Model name")
        if name_arg:
            self.client.set_model(name_arg)

    def run(self) -> None:
        self.init()
        self.help()
        try:
            while self.running:
                try:
                    cmd = Prompt.ask(f"\n[bold cyan]p{self.page_num}[/bold cyan] > ").strip()
                except (KeyboardInterrupt, EOFError):
                    print()
                    break
                if not cmd:
                    continue
                parts = cmd.split(maxsplit=1)
                head = parts[0].lower()
                tail = parts[1] if len(parts) > 1 else ""
                try:
                    if head == "exit":
                        break
                    elif head == "help":
                        self.help()
                    elif head == "next":
                        self.page_num = min(self.total_pages - 1, self.page_num + 1)
                    elif head == "prev":
                        self.page_num = max(0, self.page_num - 1)
                    elif head == "go":
                        try:
                            self.page_num = max(0, min(self.total_pages - 1, int(tail)))
                        except ValueError:
                            print("Usage: go <number>")
                    elif head == "read":
                        if tail:
                            try:
                                self.page_num = max(0, min(self.total_pages - 1, int(tail)))
                            except ValueError:
                                print("Usage: read <number>")
                                continue
                        text = self.study.page_content(self.page_num)
                        if text:
                            self.study.render_preview(self.page_num, text)
                    elif head == "ask":
                        self.study.run_explainer(self.page_num)
                    elif head == "summarize":
                        text = self.study.page_content(self.page_num)
                        if text:
                            print(self.client.summarize(text))
                    elif head == "quiz":
                        text = self.study.page_content(self.page_num)
                        if text:
                            print(self.client.quiz(text))
                    elif head == "examples":
                        text = self.study.page_content(self.page_num)
                        if text:
                            print(self.client.examples(text))
                    elif head == "rerun":
                        self.study.rerun(self.page_num)
                    elif head == "bm":
                        bm_parts = tail.split(maxsplit=1)
                        bm_head = bm_parts[0].lower() if bm_parts else ""
                        if bm_head == "add":
                            self.study.add_bookmark(self.page_num)
                        elif bm_head == "remove":
                            self.study.remove_bookmark(self.page_num)
                        elif bm_head == "list":
                            self.study.list_bookmarks()
                        else:
                            print("Bookmark commands: bm add, bm remove, bm list")
                    elif head == "note":
                        note_parts = tail.split(maxsplit=1)
                        note_head = note_parts[0].lower() if note_parts else ""
                        if note_head == "add":
                            self.study.add_note(self.page_num)
                        elif note_head == "show":
                            self.study.show_notes(self.page_num)
                        else:
                            print("Note commands: note add, note show")
                    elif head == "model":
                        self.switch_model(tail or None)
                    elif head == "export":
                        exp_parts = tail.split(maxsplit=1)
                        exp_head = exp_parts[0].lower() if exp_parts else ""
                        if exp_head == "notes":
                            self.study.export_notes()
                        elif exp_head == "conv":
                            self.study.export_conversations()
                        else:
                            print("Export commands: export notes, export conv")
                    elif head == "chapters":
                        self.chapters()
                    elif head == "range":
                        if not tail or "-" not in tail:
                            print("Usage: range <start>-<end>")
                            continue
                        a, b = tail.split("-", 1)
                        try:
                            start = max(0, min(self.total_pages - 1, int(a.strip())))
                            end = max(0, min(self.total_pages - 1, int(b.strip())))
                        except ValueError:
                            print("Usage: range <start>-<end>")
                            continue
                        if start > end:
                            start, end = end, start
                        self.console.print(
                            Panel(f"Summarizing pages {start}-{end}...", border_style="yellow")
                        )
                        chunks = []
                        for p in range(start, end + 1):
                            t = self.reader.text(p)
                            if t.strip():
                                chunks.append(t)
                        combined = "\n\n".join(chunks)
                        print(
                            self.client.ask(
                                (
                                    "Summarize and combine these page excerpts into one concise study summary:\n\n"
                                    f"{combined}"
                                ),
                                system=PROMPTS["summarize"]["system"],
                            )
                        )
                    else:
                        print(f"Unknown command: {head}")
                except KeyboardInterrupt:
                    print()
                    continue
                except Exception as exc:
                    print(f"Error: {exc}")
        finally:
            if hasattr(self, "reader") and hasattr(self.reader, "close"):
                self.reader.close()


def main() -> None:
    app = PDFStudyApp(pdf_path=Path("."))
    app.run()


if __name__ == "__main__":
    main()
