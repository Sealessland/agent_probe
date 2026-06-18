from __future__ import annotations

import curses
import json
import textwrap
from pathlib import Path

from .catalog import AgentCatalog
from .doctor import DoctorReport
from .registry import Registry, RegistryError


class ProbeTUI:
    def __init__(self, repo_root: Path, mask_profile: str = "default") -> None:
        self.repo_root = repo_root
        self.mask_profile = mask_profile
        self.registry = Registry(repo_root=repo_root, mask_profile=mask_profile)
        self.catalog: AgentCatalog | None = None
        self.doctor: DoctorReport | None = None
        self.items = []
        self.index = 0
        self.include_suppressed = False
        self.message = "Loading..."

    def run(self) -> int:
        try:
            curses.wrapper(self._main)
            return 0
        except RegistryError as exc:
            print(f"Registry error: {exc}")
            return 1

    def _main(self, stdscr: curses.window) -> None:
        curses.curs_set(0)
        stdscr.keypad(True)
        self._reload()

        while True:
            self._draw(stdscr)
            key = stdscr.getch()

            if key in (ord("q"), 27):
                return
            if key in (curses.KEY_UP, ord("k")):
                self.index = max(0, self.index - 1)
            elif key in (curses.KEY_DOWN, ord("j")):
                self.index = min(max(0, len(self.items) - 1), self.index + 1)
            elif key == ord("g"):
                self.index = 0
            elif key == ord("G") and self.items:
                self.index = len(self.items) - 1
            elif key == ord("r"):
                self._reload()
            elif key == ord("s"):
                self.include_suppressed = not self.include_suppressed
                self._apply_view()

    def _reload(self) -> None:
        self.catalog = self.registry.load()
        self.doctor = self.registry.doctor()
        self._apply_view()
        self.message = "Loaded catalog. Press q to quit, r to reload."

    def _apply_view(self) -> None:
        if self.catalog is None:
            self.items = []
            return
        self.items = self.catalog.all(include_suppressed=self.include_suppressed)
        if self.index >= len(self.items):
            self.index = max(0, len(self.items) - 1)
        mode = "including suppressed" if self.include_suppressed else "active only"
        self.message = f"View: {mode}. Press s to toggle suppressed."

    def _draw(self, stdscr: curses.window) -> None:
        stdscr.erase()
        height, width = stdscr.getmaxyx()

        if width < 80 or height < 18:
            stdscr.addstr(0, 0, "Terminal too small. Need at least 80x18.")
            stdscr.refresh()
            return

        split = max(28, width // 3)
        self._draw_header(stdscr, width)
        self._draw_list(stdscr, 2, 0, height - 4, split)
        self._draw_detail(stdscr, 2, split + 1, height - 4, width - split - 1)
        self._draw_footer(stdscr, height - 1, width)
        stdscr.refresh()

    def _draw_header(self, stdscr: curses.window, width: int) -> None:
        title = "agent-probe TUI"
        status = "doctor: ok" if self.doctor and self.doctor.ok else "doctor: failed"
        suppressed = "suppressed:on" if self.include_suppressed else "suppressed:off"
        header = f"{title} | {status} | mask:{self.mask_profile} | {suppressed}"
        stdscr.addnstr(0, 0, header.ljust(width), width, curses.A_REVERSE)

    def _draw_list(self, stdscr: curses.window, top: int, left: int, height: int, width: int) -> None:
        stdscr.addnstr(top, left, "Capabilities", width - 1, curses.A_BOLD)
        for offset, item in enumerate(self.items[: max(0, height - 1)]):
            row = top + 1 + offset
            marker = ">" if offset == self.index else " "
            suppressed = " suppressed" if item.spec.suppression.suppressed else ""
            label = f"{marker} {item.spec.id} [{item.spec.kind}/{item.spec.discovery.kind}{suppressed}]"
            attr = curses.A_REVERSE if offset == self.index else curses.A_NORMAL
            stdscr.addnstr(row, left, label.ljust(width - 1), width - 1, attr)

    def _draw_detail(self, stdscr: curses.window, top: int, left: int, height: int, width: int) -> None:
        stdscr.addnstr(top, left, "Details", width - 1, curses.A_BOLD)
        if not self.items:
            stdscr.addnstr(top + 1, left, "No capabilities registered.", width - 1)
            return

        item = self.items[self.index]
        detail = {
            "title": item.spec.title,
            "kind": item.spec.kind,
            "manager": item.spec.manager,
            "discovery": item.spec.discovery.to_dict(),
            "suppression": item.spec.suppression.to_dict(),
            "gateway": item.spec.gateway.to_dict(),
            "provenance": item.spec.provenance.to_dict(),
            "integrations": [x.to_dict() for x in item.spec.integrations],
            "source": self._display_source(item),
            "notes": item.spec.notes,
            "tags": list(item.spec.tags),
        }
        lines = json.dumps(detail, indent=2, ensure_ascii=True).splitlines()
        row = top + 1
        for line in lines[: max(0, height - 2)]:
            for chunk in textwrap.wrap(line, width=width - 1) or [""]:
                if row >= top + height:
                    return
                stdscr.addnstr(row, left, chunk, width - 1)
                row += 1

    def _draw_footer(self, stdscr: curses.window, row: int, width: int) -> None:
        warnings = 0 if self.doctor is None else len(self.doctor.warnings)
        footer = f"{self.message} | warnings: {warnings} | j/k move | g/G top/bottom | s suppressed"
        stdscr.addnstr(row, 0, footer.ljust(width), width, curses.A_REVERSE)

    @staticmethod
    def _display_source(item: object) -> str:
        resolved = item.resolved_source
        root = item.repo_root
        try:
            return str(resolved.relative_to(root))
        except ValueError:
            return str(resolved)


def run_tui(repo_root: Path, mask_profile: str = "default") -> int:
    return ProbeTUI(repo_root, mask_profile=mask_profile).run()
