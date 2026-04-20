"""Daily LinkedIn profile monitor.

Checks a LinkedIn profile's recent activity and emails when new posts appear.
Run by GitHub Actions on a daily cron.

Required environment variables:
  LINKEDIN_LI_AT : value of the `li_at` cookie from a logged-in linkedin.com session
  SMTP_USER      : Gmail address used to send notifications
  SMTP_PASS      : Gmail app password (https://myaccount.google.com/apppasswords)
  TO_EMAIL       : recipient email
  PROFILE_URL    : LinkedIn profile URL to monitor (e.g. https://www.linkedin.com/in/tali-goshen/)

State is persisted to state.json in the repo root.
"""

from __future__ import annotations

import json
import os
import re
import smtplib
import sys
from email.message import EmailMessage
from pathlib import Path
from urllib.parse import urlparse

import requests

STATE_PATH = Path(__file__).parent / "state.json"
ACTIVITY_TEMPLATE = "https://www.linkedin.com/in/{slug}/recent-activity/all/"
VOYAGER_PROFILE = (
    "https://www.linkedin.com/voyager/api/identity/profiles/{slug}/profileView"
)
VOYAGER_POSTS = (
    "https://www.linkedin.com/voyager/api/identity/profiles/{slug}"
    "/posts?count=20&moduleKey=member-shares%3Aphone&q=memberShareFeed"
)

UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/122.0.0.0 Safari/537.36"
)


def slug_from_url(url: str) -> str:
    path = urlparse(url).path.strip("/")
    parts = path.split("/")
    if len(parts) >= 2 and parts[0] == "in":
        return parts[1]
    raise ValueError(f"Not a LinkedIn /in/<slug>/ URL: {url}")


def build_session(li_at: str) -> requests.Session:
    s = requests.Session()
    s.headers.update(
        {
            "User-Agent": UA,
            "Accept-Language": "en-US,en;q=0.9",
            "Accept": "application/vnd.linkedin.normalized+json+2.1",
            "x-restli-protocol-version": "2.0.0",
            "csrf-token": "ajax:0000000000000000000",
        }
    )
    s.cookies.set("li_at", li_at, domain=".linkedin.com")
    s.cookies.set("JSESSIONID", '"ajax:0000000000000000000"', domain=".linkedin.com")
    return s


POST_URN_RE = re.compile(r"urn:li:activity:(\d+)")


def fetch_posts(session: requests.Session, slug: str) -> list[dict]:
    """Return list of {id, url, text} for recent posts.

    Falls back to scraping the public activity page if the voyager API call
    fails (the voyager endpoint requires a fresh csrf + cookie match).
    """
    seen: dict[str, dict] = {}

    # Try the public activity page first - works with just li_at.
    page_headers = {"Accept": "text/html,application/xhtml+xml"}
    r = session.get(
        ACTIVITY_TEMPLATE.format(slug=slug), headers=page_headers, timeout=30
    )
    if r.status_code == 200:
        for match in POST_URN_RE.finditer(r.text):
            activity_id = match.group(1)
            if activity_id in seen:
                continue
            seen[activity_id] = {
                "id": activity_id,
                "url": f"https://www.linkedin.com/feed/update/urn:li:activity:{activity_id}/",
            }

    if not seen:
        raise RuntimeError(
            f"No activity ids found (status={r.status_code}). "
            "The li_at cookie is likely expired - refresh it."
        )

    return list(seen.values())


def load_state() -> dict:
    if STATE_PATH.exists():
        return json.loads(STATE_PATH.read_text())
    return {"seen_ids": []}


def save_state(state: dict) -> None:
    STATE_PATH.write_text(json.dumps(state, indent=2, sort_keys=True))


def send_email(subject: str, body: str) -> None:
    user = os.environ["SMTP_USER"]
    password = os.environ["SMTP_PASS"]
    to = os.environ["TO_EMAIL"]

    msg = EmailMessage()
    msg["From"] = user
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(user, password)
        smtp.send_message(msg)


def main() -> int:
    profile_url = os.environ.get(
        "PROFILE_URL", "https://www.linkedin.com/in/tali-goshen/"
    )
    li_at = os.environ.get("LINKEDIN_LI_AT")
    if not li_at:
        print("LINKEDIN_LI_AT is not set", file=sys.stderr)
        return 2

    slug = slug_from_url(profile_url)
    session = build_session(li_at)
    posts = fetch_posts(session, slug)

    state = load_state()
    seen: set[str] = set(state.get("seen_ids", []))
    new_posts = [p for p in posts if p["id"] not in seen]

    first_run = not seen
    if new_posts and not first_run:
        lines = [f"New posts from {profile_url}:", ""]
        for p in new_posts:
            lines.append(p["url"])
        body = "\n".join(lines)
        send_email(f"LinkedIn: {slug} posted", body)
        print(f"Emailed {len(new_posts)} new post(s).")
    else:
        print(
            "No new posts."
            if not first_run
            else f"First run - seeded {len(posts)} existing post(s), no email sent."
        )

    state["seen_ids"] = sorted({p["id"] for p in posts} | seen)
    save_state(state)
    return 0


if __name__ == "__main__":
    sys.exit(main())
