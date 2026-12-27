"""How rules version 1 did on past data. Measured on 2026-12-27; see docs/TEST_RESULTS.md.

"ahead" is the average gap to owning every company equally from the same day, 0.01 being one point.
"won" of "of" counts the starting dates on which the group finished ahead.
"""


def _gap(ahead: float, won: int, of: int) -> dict:
    return {"ahead": ahead, "won": won, "of": of}


TESTED = {
    "title": "How these rules did in the past",
    "verdict": (
        "Not proven. Shares rated 'leans buy' finished ahead of owning everything on average, but "
        "about half of them finished behind, and the last three 3-year groups all did. A few big "
        "winners and good early years explain most of the gap. The short-term rating "
        "predicted nothing: all its groups did about the same."
    ),
    "long": [
        {"label": "Leans buy", "count": 211,
         "one_year": _gap(0.041, 7, 9), "three_years": _gap(0.196, 4, 7)},
        {"label": "Leans hold", "count": 2048,
         "one_year": _gap(0.001, 5, 9), "three_years": _gap(0.024, 4, 7)},
        {"label": "Leans sell", "count": 1374,
         "one_year": _gap(0.002, 3, 9), "three_years": _gap(-0.046, 2, 7)},
        {"label": "Insufficient evidence", "count": 1152,
         "one_year": _gap(-0.011, 4, 9), "three_years": _gap(-0.017, 3, 7)},
    ],
    "short": [
        {"label": "Favorable", "count": 5238, "three_months": _gap(0.002, 21, 38)},
        {"label": "Mixed", "count": 9164, "three_months": _gap(-0.001, 18, 38)},
        {"label": "Unfavorable", "count": 2715, "three_months": _gap(0.003, 17, 38)},
        {"label": "Insufficient evidence", "count": 1493, "three_months": _gap(-0.002, 19, 39)},
    ],
    "limits": [
        "It covers S&P 500 members at the end of each year from 2016 to 2025, rated only on what "
        "had been filed and traded by then. Short-term ratings were given every three months.",
        "Some companies that later failed or were bought are missing: 85 of 505 in 2016, and 6 to "
        "13 a year since 2020. That can flatter every group.",
        "Nine or seven starting dates are few, and the 3-year periods overlap, so luck could "
        "explain these gaps.",
        "Trading costs and taxes are left out. Large US companies only.",
    ],
}  # fmt: skip
