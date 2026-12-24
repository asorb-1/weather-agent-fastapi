"""Opt-in execution trace for one local request. Do not log message bodies."""

import os
from itertools import count

ENABLED = os.getenv("STUDY_TRACE") == "1"
_steps = count(1)


def trace(source: str, event: str) -> None:
    if ENABLED:
        print(f"[{next(_steps):02d}] {source} | {event}", flush=True)
