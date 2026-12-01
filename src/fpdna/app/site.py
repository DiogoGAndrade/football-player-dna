"""Build the static website bundle (one HTML page plus hosting headers) for Cloudflare Pages.

The page is self-contained: no external requests, no analytics, no fonts. The ``_headers`` file
adds a stricter Content-Security-Policy than the page's own ``<meta>`` one: only the page's exact
inline script and style blocks (by SHA-256) are allowed, instead of ``'unsafe-inline'``.
"""

from __future__ import annotations

import base64
import hashlib
import re
from pathlib import Path

from . import build_html

DATA_NOTICE = """\
Football Player DNA: data notice

Real-data build: derived from the Wyscout public soccer match event dataset
(Pappalardo & Massucco, 2019, Figshare, doi:10.6084/m9.figshare.c.4415000;
Pappalardo et al., Scientific Data 6:236, 2019), licensed CC BY 4.0
(https://creativecommons.org/licenses/by/4.0/). The data has been transformed (per-90 style
features, standardised vectors, rank lists); the figures are not Wyscout's and are not a current
assessment (season 2017/18). This is an exploratory research prototype: it measures playing style,
not quality, and is not a scouting tool.

The source code is MIT-licensed (see LICENSE). The data keeps its own licence (CC BY 4.0) and is
not covered by the MIT licence.

Demo build: every player, club and value is invented. Nothing is derived from real people.
"""


def _sha256(text: str) -> str:
    return "sha256-" + base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode()


def _inline_hashes(html: str) -> tuple[list[str], list[str]]:
    scripts = [
        _sha256(m.group(1))
        for m in re.finditer(r"<script>(.*?)</script>", html, flags=re.S)
    ]
    styles = [_sha256(m.group(1)) for m in re.finditer(r"<style>(.*?)</style>", html, flags=re.S)]
    return scripts, styles


def headers_file(html: str) -> str:
    scripts, styles = _inline_hashes(html)
    csp = (
        "default-src 'none'; "
        f"script-src {' '.join(repr_hash(h) for h in scripts)}; "
        f"style-src {' '.join(repr_hash(h) for h in styles)}; "
        "img-src data:; connect-src 'none'; base-uri 'none'; form-action 'none'; "
        "frame-ancestors 'none'"
    )
    return (
        "/*\n"
        f"  Content-Security-Policy: {csp}\n"
        "  X-Content-Type-Options: nosniff\n"
        "  Referrer-Policy: no-referrer\n"
        "  X-Frame-Options: DENY\n"
        "  Permissions-Policy: camera=(), microphone=(), geolocation=(), interest-cohort=()\n"
        "  Cross-Origin-Opener-Policy: same-origin\n"
        "  Cross-Origin-Resource-Policy: same-origin\n"
    )


def repr_hash(h: str) -> str:
    return f"'{h}'"


def minimise(data: dict) -> dict:
    """Data minimisation for a public build of real data: no birth year, no source identifiers.

    The synthetic demo is returned unchanged. Names, club, league and position stay: they are what
    the application searches and displays.
    """
    if data.get("version") == "synthetic":
        return data
    players = [
        {**{k: v for k, v in p.items() if k != "y"}, "id": f"p{i}"}
        for i, p in enumerate(data["players"])
    ]
    return {**data, "players": players}


def write_site(data: dict, out: Path, licence_text: str = "") -> list[Path]:
    """Write ``index.html``, ``_headers``, ``DATA_NOTICE.txt`` (and ``LICENSE``) into ``out``."""
    out.mkdir(parents=True, exist_ok=True)
    html = build_html(minimise(data))
    files = {
        "index.html": html,
        "_headers": headers_file(html),
        "DATA_NOTICE.txt": DATA_NOTICE,
    }
    if licence_text:
        files["LICENSE"] = licence_text
    written = []
    for name, text in files.items():
        path = out / name
        path.write_text(text, encoding="utf-8", newline="\n")
        written.append(path)
    return written
