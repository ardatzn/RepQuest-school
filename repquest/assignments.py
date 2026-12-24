"""The shared description of one student assignment.

Each student folder defines its own ``ASSIGNMENT`` in ``team/<name>/assignment.py``. The app uses
the screen name, and a test checks that the texts match the folder README.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Assignment:
    key: str
    feature: str
    student: str
    folder: str
    summary: str
    will_build: tuple[str, ...]
    acceptance_example: str

    @property
    def screen_name(self) -> str:
        """The Kivy screen name of this assignment."""
        return f"team_{self.key}"
