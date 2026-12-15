#!/usr/bin/env python3
"""Build the scrolling Last.fm card (assets/lfm-card.svg) from the live widget SVG.

The third-party widget is a static image, so its track list cannot be scrolled.
This wraps the widget's 10 most recent tracks in a 480x382 card that keeps the
header pinned and auto-scrolls the list down one row at a time, then loops.
"""
import sys
import urllib.request
import xml.etree.ElementTree as ET

USER = "evetixx"
WIDTH = 480
COUNT = 10
HEADER_H = 46
ROW_H = 56
VISIBLE_ROWS = 6
HEIGHT = HEADER_H + VISIBLE_ROWS * ROW_H  # 382

WIDGET_URL = (
    "https://lastfm-recently-played.jeffreyca.workers.dev/svg?"
    f"user={USER}&theme=light&count={COUNT}&width={WIDTH}&radius=0"
    "&bg_color=f5f8fc&text_color=15304f&artist_color=48698d&meta_color=7d98b5"
    "&accent_color=c8324a&loved_color=c8324a&logo_color=c8324a"
)

NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", NS)


def tag(name):
    return f"{{{NS}}}{name}"


def scroll_css(steps, hold_top=2.8, move=0.85, hold=1.7, hold_bottom=2.6, back=0.9, hold_end=1.0):
    """Step the list down one row at a time, hold, then scroll back up and repeat."""
    points = [(0.0, 0)]
    t, y = 0.0, 0
    t += hold_top
    points.append((t, y))
    for k in range(1, steps + 1):
        t += move
        y = -ROW_H * k
        points.append((t, y))
        t += hold
        points.append((t, y))
    t += hold_bottom
    points.append((t, y))
    t += back
    points.append((t, 0))
    t += hold_end
    total = t
    frames = []
    for (t0, y0), (t1, y1) in zip(points, points[1:]):
        ease = "ease-in-out" if y0 != y1 else "linear"
        frames.append(f"{t0 / total * 100:.3f}%{{transform:translateY({y0}px);animation-timing-function:{ease}}}")
    frames.append(f"100%{{transform:translateY(0px)}}")
    return (
        f".lfmv-scroll{{animation:lfmv-scroll {total:.2f}s linear infinite}}"
        f"@keyframes lfmv-scroll{{{''.join(frames)}}}"
    )


def build(data, now_playing=None):
    root = ET.fromstring(data)
    if root.tag != tag("svg"):
        raise ValueError("widget response is not an SVG")
    height = float(root.get("height", "0"))
    rows = round((height - HEADER_H) / ROW_H)
    if rows < 1 or float(root.get("width", "0")) != WIDTH:
        raise ValueError(f"unexpected widget geometry: {root.get('width')}x{root.get('height')}")

    style_text = "".join(ch.text or "" for ch in root if ch.tag == tag("style"))
    header, body = [], []
    started = False
    for ch in root:
        if ch.tag in (tag("title"), tag("style")):
            continue
        if not started:
            if ch.tag == tag("rect") and ch.get("y") == "0.5":
                continue  # background, redrawn at the card's own size
            header.append(ch)
            if ch.tag == tag("rect") and ch.get("y") == "45.5":
                started = True
        else:
            # drop the right-hand time column: relative times go stale between updates
            if ch.tag == tag("text") and ch.get("x") == "464":
                continue
            body.append(ch)
    if not started:
        raise ValueError("header divider not found in widget SVG")

    steps = max(0, rows - VISIBLE_ROWS)
    css = style_text + (scroll_css(steps) if steps else "") + (
        "@media (prefers-reduced-motion: reduce){.lfmv-scroll{animation:none}}"
    )

    wrapper = ET.Element(tag("svg"), {
        "width": str(WIDTH), "height": str(HEIGHT), "viewBox": f"0 0 {WIDTH} {HEIGHT}",
        "role": "img", "aria-label": root.get("aria-label") or f"Last.fm recently played - {USER}",
    })
    ET.SubElement(wrapper, tag("title")).text = f"Last.fm Recently Played - {USER}"
    ET.SubElement(wrapper, tag("style")).text = css
    defs = ET.SubElement(wrapper, tag("defs"))
    clip = ET.SubElement(defs, tag("clipPath"), {"id": "lfmv-clip"})
    ET.SubElement(clip, tag("rect"), {"x": "0", "y": str(HEADER_H), "width": str(WIDTH), "height": str(HEIGHT - HEADER_H)})
    ET.SubElement(wrapper, tag("rect"), {
        "x": "0.5", "y": "0.5", "width": str(WIDTH - 1), "height": str(HEIGHT - 1), "fill": "#f5f8fc",
    })
    viewport = ET.SubElement(wrapper, tag("g"), {"clip-path": "url(#lfmv-clip)"})
    roll = ET.SubElement(viewport, tag("g"), {"class": "lfmv-scroll"})
    inner = ET.SubElement(roll, tag("svg"), {
        "x": "0", "y": "0", "width": str(WIDTH), "height": root.get("height"),
        "viewBox": f"0 0 {WIDTH} {height:g}",
    })
    for ch in body:
        inner.append(ch)
    for ch in header:
        wrapper.append(ch)
    ET.SubElement(wrapper, tag("rect"), {
        "x": "0.5", "y": "0.5", "width": str(WIDTH - 1), "height": str(HEIGHT - 1),
        "fill": "none", "stroke": "#dce2e9",
    })
    return ET.tostring(wrapper, encoding="unicode")


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "assets/lfm-card.svg"
    req = urllib.request.Request(WIDGET_URL, headers={"User-Agent": "kdelia12-profile-readme"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read().decode("utf-8")
    svg = build(data)
    if svg.count("data:image") == 0:
        raise SystemExit("widget returned no album art; refusing to write")
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(svg + "\n")
    print(f"wrote {out} ({len(svg) + 1} bytes)")


if __name__ == "__main__":
    main()
