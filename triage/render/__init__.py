"""
render — Output formatters for triage results.

Multiple formats serve different audiences:
  - CSV: machine-readable, feeds spreadsheets and downstream automation
  - Markdown: quick human review in any text editor or GitHub
  - HTML: the polished worklist the store owner actually opens each morning
"""

from triage.render.csv_writer import write_csv
from triage.render.md_writer import write_markdown
from triage.render.html_writer import write_html

__all__ = ["write_csv", "write_markdown", "write_html"]
