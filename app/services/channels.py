"""Delivery channels for the cooperation notice.

Both builders below call `render_disclosure`. Neither of them formats the
notice itself, which is what keeps the episode detail page, the RSS item
description and the external platform export byte-identical.
"""

from __future__ import annotations

from xml.sax.saxutils import escape

from app.services.disclosure import render_disclosure, sponsor_type_label


def rss_item_description(episode) -> str:
    """The description element of one RSS item."""

    return render_disclosure(episode)


def build_rss(episodes, *, channel_title: str, channel_link: str, channel_description: str) -> str:
    """Render a minimal RSS 2.0 document for the founder column module."""

    items: list[str] = []
    for episode in episodes:
        description = rss_item_description(episode)
        items.append(
            "    <item>\n"
            f"      <title>{escape(episode.title)}</title>\n"
            f"      <guid isPermaLink=\"false\">{episode.id}</guid>\n"
            f"      <description>{escape(description)}</description>\n"
            "    </item>"
        )

    body = "\n".join(items)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0">\n'
        "  <channel>\n"
        f"    <title>{escape(channel_title)}</title>\n"
        f"    <link>{escape(channel_link)}</link>\n"
        f"    <description>{escape(channel_description)}</description>\n"
        f"{body}\n"
        "  </channel>\n"
        "</rss>\n"
    )


def platform_metadata(episode) -> dict:
    """Metadata payload handed to external audio platforms.

    Only the flags and the rendered notice travel: the system records whether an
    episode is sponsored and what disclosure accompanies it, and deliberately
    keeps no price field anywhere.
    """

    return {
        "episode_id": str(episode.id),
        "title": episode.title,
        "is_sponsored": bool(episode.is_sponsored),
        "sponsor_type": episode.sponsor_type,
        "sponsor_type_label": sponsor_type_label(episode.sponsor_type),
        "disclosure": render_disclosure(episode),
        "summary": episode.summary,
    }
