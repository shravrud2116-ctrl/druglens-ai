"""Team and product names in ONE place.

Change a name here and it updates the Home hero, the footer on every page, the
Methodology & About page, the guide PDF cover and the README (the README is a
document, so update its line by hand when the team changes).
"""

from __future__ import annotations

TEAM_NAME = "Team TriLens"
TEAM_ALTERNATIVES = ("Team MoleculeLab", "Team ToxLens")
TEAM_MEMBERS = ("Rudra Kanase", "Shravani Landge", "Kirtika Bhagat")


def team_names() -> str:
    """The three names as one readable line, e.g. 'A, B and C'."""
    names = list(TEAM_MEMBERS)
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " and " + names[-1]


def team_line() -> str:
    """Short line for the Home hero and other tight spaces."""
    return f"Built by {TEAM_NAME}: {team_names()}"


__all__ = ["TEAM_NAME", "TEAM_MEMBERS", "TEAM_ALTERNATIVES", "team_names", "team_line"]
