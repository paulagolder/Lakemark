"""tooltip.py - a short explanation that appears while the pointer rests on a widget.

    Tooltip(button, "Starts another race day on the same date ...")
"""

from __future__ import annotations

import tkinter as tk

DELAY = 500             # milliseconds the pointer rests before it shows


class Tooltip:
    def __init__(self, widget: tk.Widget, text: str, wraplength: int = 280):
        self.widget = widget
        self.text = text
        self.wraplength = wraplength
        self._window: tk.Toplevel | None = None
        self._waiting: str | None = None
        widget.bind("<Enter>", self._enter, add="+")
        widget.bind("<Leave>", self._leave, add="+")
        widget.bind("<ButtonPress>", self._leave, add="+")

    def _enter(self, _event: object = None) -> None:
        self._cancel()
        self._waiting = self.widget.after(DELAY, self._show)

    def _leave(self, _event: object = None) -> None:
        self._cancel()
        if self._window is not None:
            self._window.destroy()
            self._window = None

    def _cancel(self) -> None:
        if self._waiting is not None:
            self.widget.after_cancel(self._waiting)
            self._waiting = None

    def _show(self) -> None:
        self._waiting = None
        if not self.widget.winfo_viewable():
            return
        self._window = window = tk.Toplevel(self.widget)
        window.wm_overrideredirect(True)
        window.geometry(f"+{self.widget.winfo_rootx() + 10}"
                        f"+{self.widget.winfo_rooty() + self.widget.winfo_height() + 4}")
        tk.Label(window, text=self.text, justify="left", wraplength=self.wraplength,
                 background="#ffffe0", relief="solid", borderwidth=1,
                 padx=6, pady=4).pack()
