#!/usr/bin/env python3
"""Update the freeCodeCamp stats section in README.md.

Fetches the public freeCodeCamp profile (no login, no token), reads the
earned points and the daily practice streak, and rewrites the marked
section in README.md. If anything goes wrong, README.md is left exactly
as it was -- this script never writes guessed or empty numbers.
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
README = Path(__file__).resolve().parent.parent / "README.md"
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


def render_section(points, streak):
    if streak > 0:
        headline = (
            f"**{streak}-day unbroken streak** · "
            f"**{points} points earned**"
        )
        effort = (
            f"For {streak} days in a row I have shown up and practised, "
            "without missing a single day. "
        )
    else:
        headline = f"**{points} points earned**"
        effort = ""
    return "\n".join(
        [
            START,
            f'<h2><a href="{PROFILE_URL}">'
            '<img src="assets/freecodecamp-banner.svg" '
            'alt="Currently Learning — Every Day, Without a Break" '
            'width="800"></a></h2>',
            "",
            "Skill is not built in one big day; it is built by showing up "
            "every day, even on the hard days. On "
            f"[freeCodeCamp]({PROFILE_URL}) I practise Python and English "
            "daily, one lesson at a time.",
            "",
            f"### {headline}",
            "",
            effort
            + f"Every one of these {points} points was earned lesson by "
            "lesson through consistent daily practice — proof of "
            "discipline, not luck. This section updates automatically "
            "every day from my "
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
        original = README.read_text(encoding="utf-8")
        updated = update_readme(original, section)
    except Exception as error:  # fail safe: never touch README on error
        print(f"freeCodeCamp update skipped, README unchanged: {error}")
        return 1
    if updated == original:
        print(f"Already up to date: {points} points, streak {streak}.")
        return 0
    README.write_text(updated, encoding="utf-8")
    print(f"README updated: {points} points, streak {streak}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
