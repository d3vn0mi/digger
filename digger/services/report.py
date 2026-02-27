"""Report generation - JSON and HTML/PDF exports."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from digger.models import PersonProfile

TEMPLATE_DIR = Path(__file__).parent.parent / "templates"


def generate_json_report(profile: PersonProfile, output_path: Path) -> Path:
    """Export profile as formatted JSON."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(profile.to_json())
    return output_path


def generate_html_report(profile: PersonProfile, output_path: Path | None = None) -> str:
    """Generate an HTML report for a profile.

    Args:
        profile: The person profile.
        output_path: Optional path to write the HTML file.

    Returns:
        The HTML content string.
    """
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIR)),
        autoescape=select_autoescape(["html"]),
    )
    template = env.get_template("report.html")

    html = template.render(
        profile=profile,
        summary=profile.to_summary_dict(),
        generated_at=datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
    )

    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(html)

    return html


def generate_pdf_report(profile: PersonProfile, output_path: Path) -> Path:
    """Generate a PDF report from the HTML template.

    Requires weasyprint to be installed.
    """
    html_content = generate_html_report(profile)

    try:
        from weasyprint import HTML

        HTML(string=html_content).write_pdf(str(output_path))
    except ImportError:
        # Fallback: save as HTML if weasyprint not available
        fallback = output_path.with_suffix(".html")
        fallback.write_text(html_content)
        return fallback

    return output_path
