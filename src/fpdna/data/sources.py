"""Pinned manifest of the public Wyscout soccer match event dataset (Pappalardo & Massucco).

Every entry was read from the Figshare API (``https://api.figshare.com/v2/articles/{id}``)
on 2026-11-10. Each article states the licence CC BY 4.0. Sizes and MD5 checksums are the
values Figshare reports (``size`` and ``computed_md5``) and are verified after download.
"""

from __future__ import annotations

from dataclasses import dataclass

COLLECTION_DOI = "10.6084/m9.figshare.c.4415000"
COLLECTION_VERSION = 5
PAPER_DOI = "10.1038/s41597-019-0247-7"
LICENCE = "CC BY 4.0"
LICENCE_URL = "https://creativecommons.org/licenses/by/4.0/"


@dataclass(frozen=True)
class SourceFile:
    key: str
    article_id: int
    article_doi: str
    file_id: int
    filename: str
    size: int
    md5: str
    required: bool
    purpose: str

    @property
    def url(self) -> str:
        return f"https://ndownloader.figshare.com/files/{self.file_id}"


SOURCES: tuple[SourceFile, ...] = (
    SourceFile("events", 7770599, "10.6084/m9.figshare.7770599.v1", 14464685, "events.zip",
               77323413, "7c20e8647e7eda58d7838a0c7b1ec6ab", True,
               "On-ball events with type, tags, coordinates and timestamps"),
    SourceFile("matches", 7770422, "10.6084/m9.figshare.7770422.v1", 14464622, "matches.zip",
               645097, "51d80beb17480919f69a53a0152c2d71", True,
               "Match metadata, line-ups, benches and substitutions"),
    SourceFile("players", 7765196, "10.6084/m9.figshare.7765196.v3", 15073721, "players.json",
               1737347, "f28ddf6326281efeda6488b2169f5609", True,
               "Player identity and coarse role"),
    SourceFile("teams", 7765310, "10.6084/m9.figshare.7765310.v3", 15073697, "teams.json",
               27404, "1381ff9449f21105090729cf0e086b5b", True, "Team identity"),
    SourceFile("competitions", 7765316, "10.6084/m9.figshare.7765316.v4", 15073685,
               "competitions.json", 1209, "3dc210a4805dda5337b0ff9f7eaa407a", True,
               "Competition identity"),
    SourceFile("eventid2name", 11743836, "10.6084/m9.figshare.11743836.v1", 21385245,
               "eventid2name.csv", 1001, "46daf16100ece0c743eedc9adcfea162", True,
               "Event and sub-event id to name mapping"),
    SourceFile("tags2name", 11743818, "10.6084/m9.figshare.11743818.v1", 21385239,
               "tags2name.csv", 1754, "e7acb14918d00e40c80a898b1da8fc39", True,
               "Tag id to name mapping"),
    # Not downloaded by default. PlayeRank is a performance-quality score, which this
    # project deliberately does not use ("plays like" is not "is as good as").
    SourceFile("playerank", 9361148, "10.6084/m9.figshare.9361148.v1", 16972010,
               "playerank.json", 6241757, "dbb3671e04eb37f30ef4006986748812", False,
               "Performance ranking (not used: quality, not style)"),
    SourceFile("referees", 8082665, "10.6084/m9.figshare.8082665.v1", 15074030,
               "referees.json", 196709, "6b5b5612e128238f0f28a355cc13796a", False,
               "Referees (not needed)"),
    SourceFile("coaches", 8082650, "10.6084/m9.figshare.8082650.v1", 15073868,
               "coaches.json", 70664, "ee8afad14b5be622b1d3560d15248778", False,
               "Coaches (not needed for Phase 0)"),
)


def required_sources() -> tuple[SourceFile, ...]:
    return tuple(s for s in SOURCES if s.required)


def source(key: str) -> SourceFile:
    for s in SOURCES:
        if s.key == key:
            return s
    raise KeyError(key)
