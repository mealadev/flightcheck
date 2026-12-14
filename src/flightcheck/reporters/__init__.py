"""Incident report emitters (JSON and Markdown)."""

from flightcheck.reporters.json_out import render_json
from flightcheck.reporters.markdown import render_markdown

__all__ = ["render_json", "render_markdown"]
