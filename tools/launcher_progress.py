#!/usr/bin/env python3
"""Build progress/ETA helpers for the desktop launcher."""

from __future__ import annotations


def format_eta(elapsed: float, fraction: float) -> str:
    """Format a remaining-time estimate from elapsed seconds and progress."""
    if fraction < 0.05 or elapsed < 2.0:
        return "ETA --:--"
    if fraction >= 1.0:
        return "ETA 00:00"
    remaining = elapsed * (1.0 - fraction) / fraction
    remaining = max(0, min(5999, int(round(remaining))))
    return f"ETA {remaining // 60:02d}:{remaining % 60:02d}"
