"""Plain-language help. One entry per line, metric or idea.

Kept as data, separate from any screen, so M3B can write each entry out as a Learn note:
`id` becomes the note's stable name and `related` its links.
"""

from .entries import ENTRIES, Entry

__all__ = ["ENTRIES", "Entry"]
