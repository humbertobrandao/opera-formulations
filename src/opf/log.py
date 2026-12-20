"""One-line progress messages.

Every line starts with a timestamp and the identity of the job that printed
it, so that lines written by cells running in parallel can be told apart in a
shared log. Output is flushed at once because runs are followed with tail -f.
"""

from __future__ import annotations

import time


def say(tag: str, message: str) -> None:
    """Print one progress line: '<timestamp> [<tag>] <message>'."""
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    print(f"{stamp} [{tag}] {message}", flush=True)
