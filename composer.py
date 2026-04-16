"""
Email composer.

Builds both an HTML and a plain-text version of the daily digest from a dict
of {topic: [Article, ...]} returned by fetcher.fetch_all_articles().
"""

import html as _html_lib
from datetime import datetime
from typing import Optional

from fetcher import Article

# ---------------------------------------------------------------------------
# Colour palette (used inline because most email clients strip <style> blocks)
# ---------------------------------------------------------------------------
C = {
    "dark": "#1a1a2e",
    "red": "#c0392b",
    "text": "#333333",
    "muted": "#777777",
    "border": "#e0e0e0",
    "bg": "#f5f5f5",
    "white": "#ffffff",
}

# One colour per topic section (cycles if more topics than colours)
SECTION_COLOURS = [
    "#2c3e50", "#c0392b", "#27ae60", "#2980b9",
    "#8e44ad", "#e67e22", "#16a085", "#d35400",
    "#1abc9c", "#e74c3c",
]


def _e(text: str) -> str:
    """HTML-escape a value."""
    return _html_lib.escape(str(text)) if text else ""


# ---------------------------------------------------------------------------
# HTML building blocks
# ---------------------------------------------------------------------------


def _article_html(article: Article, accent: str) -> str:
    excerpt_block = (
        f'<p style="font-size:14px;color:{C["text"]};line-height:1.65;margin:6px 0 0 0;">'
        f"{_e(article.excerpt)}</p>"
        if article.excerpt
        else ""
    )
    date_part = (
        f'&nbsp;<span style="color:{C["muted"]};">&middot; {_e(article.published_at)}</span>'
        if article.published_at
        else ""
    )
    return (
        f'<div style="margin-bottom:22px;padding-bottom:22px;'
        f'border-bottom:1px solid {C["border"]};">'
        f'<p style="margin:0 0 5px 0;font-size:11px;text-transform:uppercase;'
        f'letter-spacing:0.6px;font-weight:700;color:{accent};">'
        f"{_e(article.source)}{date_part}</p>"
        f'<h3 style="margin:0 0 0 0;font-size:17px;font-weight:600;line-height:1.3;">'
        f'<a href="{_e(article.url)}" target="_blank" '
        f'style="color:{C["dark"]};text-decoration:none;">'
        f"{_e(article.title)}</a></h3>"
        f"{excerpt_block}"
        f"</div>"
    )


def _section_html(label: str, articles: list, colour: str) -> str:
    if not articles:
        return ""
    articles_html = "".join(_article_html(a, colour) for a in articles)
    return (
        f'<div style="margin-bottom:36px;">'
        f'<div style="display:inline-block;background:{colour};'
        f'padding:6px 14px;margin-bottom:18px;">'
        f'<span style="font-size:11px;font-weight:800;text-transform:uppercase;'
        f'letter-spacing:2.5px;color:{C["white"]};">{_e(label)}</span>'
        f"</div>"
        f"{articles_html}"
        f"</div>"
    )


def _build_html(sections: list, total_articles: int, total_topics: int, today: str, topics: list) -> str:
    """Assemble the full HTML email string."""
    sections_html = "".join(sections) or (
        f'<p style="color:{C["muted"]};text-align:center;padding:40px 0;">'
        "No articles found today. Check your topics or API key.</p>"
    )

    topic_list = ", ".join(topics)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Daily Press Clips &mdash; {_e(today)}</title>
</head>
<body style="margin:0;padding:0;background:{C["bg"]};font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Arial,sans-serif;">
<div style="max-width:660px;margin:0 auto;background:{C["white"]};">

  <!-- Header -->
  <div style="background:{C["dark"]};padding:30px 40px 28px;">
    <p style="margin:0 0 6px 0;font-size:10px;font-weight:800;text-transform:uppercase;
              letter-spacing:3.5px;color:{C["red"]};">Daily Press Clips</p>
    <p style="margin:0;font-size:24px;font-weight:300;color:{C["white"]};line-height:1.2;">{_e(today)}</p>
    <p style="margin:8px 0 0 0;font-size:12px;color:rgba(255,255,255,0.45);">
      {total_articles}&nbsp;article{"s" if total_articles != 1 else ""}
      &nbsp;&middot;&nbsp;
      {total_topics}&nbsp;topic{"s" if total_topics != 1 else ""}
    </p>
  </div>

  <!-- Body -->
  <div style="padding:32px 40px 8px;">
    {sections_html}
  </div>

  <!-- Footer -->
  <div style="background:{C["bg"]};padding:18px 40px;border-top:1px solid {C["border"]};">
    <p style="margin:0;font-size:11px;color:{C["muted"]};line-height:1.7;">
      <strong>Topics:</strong> {_e(topic_list)}<br>
      To manage topics, sources, or schedule:
      <code style="background:#e8e8e8;padding:1px 4px;border-radius:3px;">python main.py --help</code>
    </p>
  </div>

</div>
</body>
</html>"""


# ---------------------------------------------------------------------------
# Plain-text builder
# ---------------------------------------------------------------------------


def _build_text(articles_by_section: list, topics: list, today: str) -> str:
    lines = [
        "DAILY PRESS CLIPS",
        today,
        "=" * 60,
        "",
    ]
    for label, articles in articles_by_section:
        if not articles:
            continue
        lines.append(label.upper())
        lines.append("-" * len(label))
        for a in articles:
            meta = f"[{a.source}]" + (f"  {a.published_at}" if a.published_at else "")
            lines.append(f"\n{meta}")
            lines.append(a.title)
            if a.excerpt:
                lines.append(a.excerpt)
            lines.append(a.url)
        lines.append("")
    lines += [
        "=" * 60,
        f"Topics: {', '.join(topics)}",
        "Generated by Daily Press Clips — python main.py --help",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def compose_email(articles: dict, cfg: dict) -> tuple:
    """
    Build subject, HTML body, and plain-text body from *articles*.

    Parameters
    ----------
    articles : dict
        Output of fetcher.fetch_all_articles().  Keys are topic strings plus
        the optional '__whitelist__' key.
    cfg : dict
        Loaded application configuration.

    Returns
    -------
    (subject, html_body, text_body) : tuple[str, str, str]
    """
    topics: list = cfg.get("topics", [])
    today = datetime.now().strftime("%A, %B %-d, %Y")

    # --- Build ordered section list ------------------------------------
    # 1. "Trusted Sources" (whitelist extras) always appears first if present
    # 2. Then one section per topic in the order the user configured them

    html_sections = []
    text_sections = []
    total_articles = 0
    active_topics = 0

    wl_articles = articles.get("__whitelist__", [])
    if wl_articles:
        html_sections.append(_section_html("From Your Trusted Sources", wl_articles, C["red"]))
        text_sections.append(("From Your Trusted Sources", wl_articles))
        total_articles += len(wl_articles)

    for i, topic in enumerate(topics):
        topic_articles = articles.get(topic, [])
        if not topic_articles:
            continue
        colour = SECTION_COLOURS[i % len(SECTION_COLOURS)]
        html_sections.append(_section_html(topic, topic_articles, colour))
        text_sections.append((topic, topic_articles))
        total_articles += len(topic_articles)
        active_topics += 1

    # --- Subject -------------------------------------------------------
    date_short = datetime.now().strftime("%B %-d")
    preview_topics = ", ".join(topics[:3])
    if len(topics) > 3:
        preview_topics += f" +{len(topics) - 3} more"
    subject = f"Daily Press Clips — {date_short}: {preview_topics}"

    html_body = _build_html(html_sections, total_articles, active_topics, today, topics)
    text_body = _build_text(text_sections, topics, today)

    return subject, html_body, text_body
