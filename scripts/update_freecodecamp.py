#!/usr/bin/env python3
"""Update the freeCodeCamp stats section in README.md.

Fetches the public freeCodeCamp profile (no login, no token), reads the
earned points and the daily practice streak, rewrites the marked
section in README.md, and regenerates the animated stats card
(assets/freecodecamp-stats.svg) with the same live numbers. If anything
goes wrong, neither file is touched -- this script never writes
guessed or empty numbers.
"""

import json
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

USERNAME = "faisal_adittya"
PROFILE_URL = f"https://www.freecodecamp.org/{USERNAME}"
# Verified working 2026-12-22: the endpoint without the "/api" prefix.
# The older "/api/..." paths return 404; kept as fallbacks in case
# freeCodeCamp moves the route again.
API_URLS = [
    f"https://api.freecodecamp.org/users/get-public-profile?username={USERNAME}",
    f"https://api.freecodecamp.org/api/users/get-public-profile?username={USERNAME}",
    "https://api.freecodecamp.org/internal/api/users/get-public-profile"
    f"?username={USERNAME}",
]
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": PROFILE_URL,
}
ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
STATS_SVG = ROOT / "assets" / "freecodecamp-stats.svg"
START = "<!-- FCC:START -->"
END = "<!-- FCC:END -->"
# Bangladesh time (UTC+6, no daylight saving) -- the learner's own day.
LOCAL_TZ = timezone(timedelta(hours=6))


def fetch_profile():
    """Try each known endpoint; raise only if every one fails."""
    errors = []
    for url in API_URLS:
        for _attempt in range(2):
            try:
                request = urllib.request.Request(url, headers=HEADERS)
                with urllib.request.urlopen(request, timeout=30) as response:
                    return json.load(response)
            except Exception as error:  # try the next endpoint
                errors.append(f"{url}: {error}")
    raise RuntimeError("All freeCodeCamp endpoints failed: " + "; ".join(errors))


def extract_user(data):
    """Return the user dict from the API response, whatever its shape."""
    if not isinstance(data, dict):
        raise ValueError("Unexpected API response")
    entities = data.get("entities", {})
    users = entities.get("user", {}) if isinstance(entities, dict) else {}
    if isinstance(users, dict) and users:
        if USERNAME in users:
            return users[USERNAME]
        return next(iter(users.values()))
    if "points" in data:
        return data
    raise ValueError("User not found in API response")


def current_streak(timestamps, today=None):
    """Consecutive practice days ending today (or yesterday).

    Accepts epoch seconds (the API's `calendar` keys) or milliseconds.
    Returns 0 when the streak cannot be derived, so the caller can
    leave the streak out instead of showing a wrong number.
    """
    if not timestamps:
        return 0
    days = set()
    for ts in timestamps:
        try:
            value = int(ts)
            seconds = value / 1000 if value > 10**11 else value
            moment = datetime.fromtimestamp(seconds, tz=LOCAL_TZ)
        except (TypeError, ValueError, OSError):
            continue
        days.add(moment.date())
    if not days:
        return 0
    today = today or datetime.now(LOCAL_TZ).date()
    last = max(days)
    if last not in (today, today - timedelta(days=1)):
        return 0
    streak = 0
    day = last
    while day in days:
        streak += 1
        day -= timedelta(days=1)
    return streak


def _flame(cx):
    """Flickering flame with rising sparks, centred on cx."""
    sparks = "".join(
        f'<circle cx="{cx + dx}" cy="96" r="{r}" fill="#fcd34d">'
        f'<animate attributeName="cy" values="96;38" dur="{dur}s" '
        f'begin="{begin}s" repeatCount="indefinite"/>'
        f'<animate attributeName="opacity" values="0;1;0" '
        f'keyTimes="0;.25;1" dur="{dur}s" begin="{begin}s" '
        f'repeatCount="indefinite"/></circle>'
        for dx, r, dur, begin in [
            (-26, 2.2, 2.6, 0),
            (-9, 1.7, 3.2, 0.7),
            (12, 2.4, 2.9, 1.3),
            (27, 1.5, 2.3, 1.8),
        ]
    )
    return (
        f'<circle cx="{cx}" cy="60" r="46" fill="url(#glow)">'
        '<animate attributeName="opacity" values=".45;.95;.6;1;.45" '
        'dur="1.8s" repeatCount="indefinite"/>'
        '<animate attributeName="r" values="40;50;43;51;40" '
        'dur="1.8s" repeatCount="indefinite"/></circle>'
        + sparks
        + f'<g transform="translate({cx},80)"><g>'
        '<animateTransform attributeName="transform" type="scale" '
        'values="1 1;1.06 1.12;.97 1.05;1.04 1.15;1 1" dur="1.8s" '
        'repeatCount="indefinite"/>'
        '<path d="M0,-38 C3,-27 15,-21 15,-9 C15,1 8,7 0,7 '
        'C-8,7 -15,1 -15,-9 C-15,-17 -9,-21 -6,-28 '
        'C-4,-22 -2,-20 0,-18 C-1,-26 -1,-32 0,-38 Z" '
        'fill="url(#flame)"/>'
        '<path d="M0,-19 C3,-13 8,-10 8,-4 C8,2 4,6 0,6 '
        'C-4,6 -8,2 -8,-4 C-8,-10 -3,-13 0,-19 Z" '
        'fill="#fff7ed" opacity=".92">'
        '<animate attributeName="opacity" values=".75;1;.85;1;.75" '
        'dur="1.4s" repeatCount="indefinite"/></path>'
        "</g></g>"
    )


def _star(cx):
    """Glowing, slowly turning star, centred on cx."""
    return (
        f'<circle cx="{cx}" cy="60" r="46" fill="url(#starglow)">'
        '<animate attributeName="opacity" values=".5;1;.65;1;.5" '
        'dur="2.6s" repeatCount="indefinite"/>'
        '<animate attributeName="r" values="40;50;44;50;40" '
        'dur="2.6s" repeatCount="indefinite"/></circle>'
        f'<g transform="translate({cx},60)"><g>'
        '<animateTransform attributeName="transform" type="scale" '
        'values="1;1.12;1" dur="2.6s" repeatCount="indefinite"/>'
        '<path d="M0,-32 L8,-11 L30,-10 L12,4 L18,27 L0,14 '
        'L-18,27 L-12,4 L-30,-10 L-8,-11 Z" fill="url(#stargold)" '
        'stroke="#fde68a" stroke-width="1.4" stroke-linejoin="round"/>'
        '<circle cx="0" cy="0" r="5" fill="#fff7ed">'
        '<animate attributeName="opacity" values=".7;1;.7" '
        'dur="1.8s" repeatCount="indefinite"/></circle>'
        "</g></g>"
    )


def _panel(x, width, cx, icon, number, gradient, label):
    return (
        f'<rect x="{x}" y="20" width="{width}" height="204" rx="16" '
        'fill="#ffffff" fill-opacity=".04" stroke="url(#aurora)" '
        'stroke-opacity=".55" stroke-width="1.2"/>'
        + icon
        + f'<text x="{cx}" y="166" text-anchor="middle" '
        'font-family="Segoe UI, Arial, sans-serif" font-size="92" '
        f'font-weight="800" fill="url(#{gradient})">{number}'
        '<animate attributeName="opacity" values="1;.88;1" dur="3s" '
        'repeatCount="indefinite"/></text>'
        f'<text x="{cx}" y="198" text-anchor="middle" '
        'font-family="Segoe UI, Arial, sans-serif" font-size="20" '
        'font-weight="700" letter-spacing="3" fill="#f0f6fc">'
        f"{label}</text>"
        f'<rect x="{cx - 55}" y="208" width="110" height="3.5" rx="2" '
        'fill="url(#aurora)">'
        f'<animate attributeName="x" values="{cx - 35};{cx - 75};'
        f'{cx - 35}" dur="4.2s" repeatCount="indefinite"/>'
        '<animate attributeName="width" values="70;150;70" dur="4.2s" '
        'repeatCount="indefinite"/></rect>'
    )


def render_stats_svg(points, streak):
    """Animated stats card; numbers are the live streak and points."""
    if streak > 0:
        aria = (
            f"{streak}-day unbroken streak and {points} points earned "
            "on freeCodeCamp"
        )
        panels = (
            _panel(
                22, 368, 206, _flame(206), streak, "numstreak",
                "DAY UNBROKEN STREAK",
            )
            + '<line x1="400" y1="34" x2="400" y2="210" '
            'stroke="url(#aurora)" stroke-opacity=".45" '
            'stroke-width="1.2"/>'
            + _panel(
                410, 368, 594, _star(594), points, "numpoints",
                "POINTS EARNED",
            )
        )
    else:
        # Streak unknown: points-only card, never a guessed streak.
        aria = f"{points} points earned on freeCodeCamp"
        panels = _panel(
            160, 480, 400, _star(400), points, "numpoints",
            "POINTS EARNED",
        )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="800" height="244" viewBox="0 0 800 244" role="img" aria-label="{aria}">
<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0b1220"/><stop offset=".55" stop-color="#0d1117"/><stop offset="1" stop-color="#0a1f1c"/></linearGradient>
<linearGradient id="aurora" x1="-1" y1="0" x2="0" y2="0">
<stop offset="0" stop-color="#34d399"/><stop offset=".45" stop-color="#22d3ee"/><stop offset=".75" stop-color="#fbbf24"/><stop offset="1" stop-color="#34d399"/>
<animate attributeName="x1" values="-1;0;-1" dur="6s" repeatCount="indefinite"/>
<animate attributeName="x2" values="0;1;0" dur="6s" repeatCount="indefinite"/>
</linearGradient>
<linearGradient id="flame" x1="0" y1="1" x2="0" y2="0">
<stop offset="0" stop-color="#f97316"/><stop offset=".55" stop-color="#fbbf24"/><stop offset="1" stop-color="#fde68a"/>
<animate attributeName="y1" values="1;.82;1" dur="1.6s" repeatCount="indefinite"/>
</linearGradient>
<linearGradient id="stargold" x1="0" y1="1" x2="0" y2="0">
<stop offset="0" stop-color="#d97706"/><stop offset=".55" stop-color="#fbbf24"/><stop offset="1" stop-color="#fef3c7"/>
<animate attributeName="y1" values="1;.8;1" dur="2.2s" repeatCount="indefinite"/>
</linearGradient>
<linearGradient id="numstreak" x1="-1" y1="0" x2="0" y2="0">
<stop offset="0" stop-color="#f97316"/><stop offset=".5" stop-color="#fbbf24"/><stop offset="1" stop-color="#fde68a"/>
<animate attributeName="x1" values="-1;0;-1" dur="4s" repeatCount="indefinite"/>
<animate attributeName="x2" values="0;1;0" dur="4s" repeatCount="indefinite"/>
</linearGradient>
<linearGradient id="numpoints" x1="-1" y1="0" x2="0" y2="0">
<stop offset="0" stop-color="#34d399"/><stop offset=".5" stop-color="#22d3ee"/><stop offset="1" stop-color="#a5f3fc"/>
<animate attributeName="x1" values="-1;0;-1" dur="4.6s" repeatCount="indefinite"/>
<animate attributeName="x2" values="0;1;0" dur="4.6s" repeatCount="indefinite"/>
</linearGradient>
<linearGradient id="shine" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".13"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<radialGradient id="orb"><stop offset="0" stop-color="#34d399" stop-opacity=".45"/><stop offset="1" stop-color="#34d399" stop-opacity="0"/></radialGradient>
<radialGradient id="glow"><stop offset="0" stop-color="#fbbf24" stop-opacity=".65"/><stop offset="1" stop-color="#fbbf24" stop-opacity="0"/></radialGradient>
<radialGradient id="starglow"><stop offset="0" stop-color="#22d3ee" stop-opacity=".55"/><stop offset="1" stop-color="#22d3ee" stop-opacity="0"/></radialGradient>
<clipPath id="clip"><rect x="2" y="4" width="796" height="236" rx="20"/></clipPath>
</defs>
<rect x="2" y="4" width="796" height="236" rx="20" fill="url(#bg)"/>
<g clip-path="url(#clip)">
<circle cx="720" cy="10" r="110" fill="url(#orb)"><animate attributeName="cx" values="660;760;660" dur="9s" repeatCount="indefinite"/><animate attributeName="opacity" values=".6;1;.6" dur="4.5s" repeatCount="indefinite"/></circle>
<circle cx="90" cy="244" r="90" fill="url(#orb)" opacity=".5"><animate attributeName="cx" values="50;150;50" dur="11s" repeatCount="indefinite"/></circle>
<rect x="-280" y="0" width="230" height="244" fill="url(#shine)" transform="skewX(-18)"><animate attributeName="x" values="-320;1020;1020" keyTimes="0;.55;1" dur="5.5s" repeatCount="indefinite"/></rect>
</g>
<rect x="2" y="4" width="796" height="236" rx="20" fill="none" stroke="url(#aurora)" stroke-width="1.6"><animate attributeName="opacity" values=".55;1;.55" dur="3.6s" repeatCount="indefinite"/></rect>
{panels}
</svg>
'''


def render_section(points, streak):
    if streak > 0:
        alt = (
            f"{streak}-day unbroken streak and {points} points "
            "earned on freeCodeCamp"
        )
        effort = (
            f"For {streak} days in a row I have shown up and practised, "
            "without missing a single day. "
        )
    else:
        alt = f"{points} points earned on freeCodeCamp"
        effort = ""
    return "\n".join(
        [
            START,
            f'<h2><a href="{PROFILE_URL}">'
            '<img src="assets/freecodecamp-banner-v2.svg" '
            'alt="Currently Learning — Every Day, Without a Break" '
            'width="800"></a></h2>',
            "",
            "Skill is not built in one big day; it is built by showing up "
            "every day, even on the hard days. On "
            f"[freeCodeCamp]({PROFILE_URL}) I practise Python, HTML, "
            "English and Cybersecurity daily, one lesson at a time.",
            "",
            f'<a href="{PROFILE_URL}">'
            '<img src="assets/freecodecamp-stats.svg" '
            f'alt="{alt}" width="800"></a>',
            "",
            effort
            + f"Every one of these {points} points was earned lesson by "
            "lesson through consistent daily practice — proof of "
            "discipline, not luck. I have also completed freeCodeCamp's "
            "cybersecurity video lessons, which carry no points. "
            "This section updates automatically every day "
            "from my "
            f"[freeCodeCamp profile]({PROFILE_URL}).",
            END,
        ]
    )


def update_readme(text, section):
    pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.DOTALL)
    if not pattern.search(text):
        raise ValueError("FCC markers not found in README.md")
    return pattern.sub(lambda _: section, text, count=1)


def main():
    try:
        user = extract_user(fetch_profile())
        points = user.get("points")
        if not isinstance(points, int) or points <= 0:
            raise ValueError(f"Invalid points value: {points!r}")
        calendar = user.get("calendar") or {}
        timestamps = list(calendar.keys()) if isinstance(calendar, dict) else []
        timestamps += user.get("progressTimestamps") or []
        streak = current_streak(timestamps)
        section = render_section(points, streak)
        card = render_stats_svg(points, streak)
        original = README.read_text(encoding="utf-8")
        updated = update_readme(original, section)
        old_card = (
            STATS_SVG.read_text(encoding="utf-8")
            if STATS_SVG.exists()
            else None
        )
    except Exception as error:
        # Fail safe: never touch README or the card on error.
        print(
            "freeCodeCamp update skipped, README and card unchanged: "
            f"{error}"
        )
        return 1
    if updated == original and card == old_card:
        print(f"Already up to date: {points} points, streak {streak}.")
        return 0
    STATS_SVG.parent.mkdir(parents=True, exist_ok=True)
    if card != old_card:
        STATS_SVG.write_text(card, encoding="utf-8")
    if updated != original:
        README.write_text(updated, encoding="utf-8")
    print(
        f"README and stats card updated: {points} points, "
        f"streak {streak}."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
