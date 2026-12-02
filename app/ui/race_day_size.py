"""race_day_size.py - the size a new race day starts with, as two boxes in a dialog.

    fields = RaceDaySizeFields(frame, (4, 5))     # races and rows
    fields.grid(row=..., column=1, sticky="w")
    races, rows = fields.get()                    # raises ValueError, with a message to show

Used in the club's details (the size its new competitions start with) and the competition's
(the size its new race days start with).
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from ..model.limits import MAX_PLACES, MAX_RACES, size_problem

HINT_TEXT = f"the table a new race day starts with: up to {MAX_RACES} races and {MAX_PLACES} rows"


class RaceDaySizeFields(ttk.Frame):
    def __init__(self, parent: tk.Misc, size: tuple[int, int]):
        super().__init__(parent)
        races, rows = size
        self.races_var = tk.StringVar(value=str(races))
        self.rows_var = tk.StringVar(value=str(rows))
        ttk.Spinbox(self, from_=1, to=MAX_RACES, textvariable=self.races_var,
                    width=4).pack(side="left")
        ttk.Label(self, text="races").pack(side="left", padx=(4, 12))
        ttk.Spinbox(self, from_=1, to=MAX_PLACES, textvariable=self.rows_var,
                    width=4).pack(side="left")
        ttk.Label(self, text="rows").pack(side="left", padx=(4, 0))

    @property
    def variables(self) -> tuple[tk.StringVar, tk.StringVar]:
        return self.races_var, self.rows_var

    def get(self) -> tuple[int, int]:
        """The races and rows. Raises ValueError if they are not whole numbers within the limits."""
        races, rows = (_number(var.get()) for var in self.variables)
        problem = size_problem(races, rows)
        if problem:
            raise ValueError(problem)
        return races, rows


def _number(text: str) -> int:
    """The whole number typed; anything else: 0, which size_problem refuses."""
    text = text.strip()
    return int(text) if text.isdigit() else 0
