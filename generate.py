# /// script
# dependencies = [
#   "ics==0.7.2",
#   "tatsu==5.16.0",
# ]
# ///

import json
import os
import urllib.request
from datetime import datetime, timedelta, timezone

from ics import Calendar, Event
from ics.grammar.parse import ContentLine

GQL_URL = "https://api.meetup.com/gql2"
GROUPS_FILE = "groups.txt"
HORIZON_DAYS = int(os.environ.get("MEETUP_HORIZON_DAYS", "60"))
QUERY = """
query($urlname: String!, $after: String, $from: DateTime, $to: DateTime) {
  groupByUrlname(urlname: $urlname) {
    name
    events(first: 50, after: $after, sort: ASC,
           filter: { status: [ACTIVE], afterDateTime: $from, beforeDateTime: $to }) {
      pageInfo { hasNextPage endCursor }
      edges { node {
        id title description dateTime endTime eventType eventUrl
        venue { name address city }
      } }
    }
  }
}
"""


def gql(variables: dict) -> dict:
    req = urllib.request.Request(
        GQL_URL,
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={"Content-Type": "application/json", "apollographql-client-name": "meetup.berlin"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        out = json.load(resp)
    if out.get("errors"):
        raise ValueError(f"GraphQL errors for {variables['urlname']}: {out['errors']}")
    return out["data"]


def group_events(urlname: str, start: datetime, end: datetime):
    after = None
    while True:
        data = gql({"urlname": urlname, "after": after, "from": start.isoformat(), "to": end.isoformat()})
        group = data.get("groupByUrlname")
        if not group:
            print(f"Group not found: {urlname}")
            return
        for edge in group["events"]["edges"]:
            yield group["name"], edge["node"]
        page = group["events"]["pageInfo"]
        if not page["hasNextPage"]:
            return
        after = page["endCursor"]


def to_ics_event(group_name: str, node: dict) -> Event:
    ev = Event()
    ev.name = node["title"]
    ev.begin = datetime.fromisoformat(node["dateTime"])
    ev.end = datetime.fromisoformat(node["endTime"]) if node.get("endTime") else ev.begin + timedelta(hours=2)

    venue = node.get("venue") or {}
    parts = [p for p in (venue.get("address"), venue.get("city")) if p]
    ev.location = ", ".join(parts) or venue.get("name") or "Berlin, Germany"

    ev.url = node.get("eventUrl", "")
    description = f"Group: {group_name}"
    if node.get("description"):
        description += f"\n\n{node['description']}"
    if node.get("eventUrl"):
        description += f"\n\nEvent URL: {node['eventUrl']}"
    ev.description = description

    now = datetime.now(timezone.utc)
    ev.created = now
    ev.last_modified = now
    ev.uid = f"{node['id']}@berlin-meetup-events.com"
    return ev


def generate_ics(output_file: str):
    with open(GROUPS_FILE, encoding="utf-8") as f:
        groups = [line.strip() for line in f if line.strip() and not line.startswith("#")]

    calendar = Calendar()
    calendar.extra.extend([
        ContentLine(name="PRODID", value="-//Berlin Meetup Events//EN"),
        ContentLine(name="CALSCALE", value="GREGORIAN"),
        ContentLine(name="METHOD", value="PUBLISH"),
        ContentLine(name="X-WR-CALNAME", value="Berlin Meetup Events"),
        ContentLine(name="X-WR-CALDESC", value="In-person meetup events in Berlin"),
        ContentLine(name="X-WR-TIMEZONE", value="Europe/Berlin"),
    ])

    start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=HORIZON_DAYS)
    for urlname in groups:
        count = 0
        for group_name, node in group_events(urlname, start, end):
            if node.get("eventType") == "ONLINE" or not node.get("dateTime"):
                continue
            calendar.events.add(to_ics_event(group_name, node))
            count += 1
        print(f"{urlname}: {count} in-person events")

    with open(output_file, "w", encoding="utf-8") as f:
        f.writelines(calendar)


if __name__ == "__main__":
    generate_ics("out/berlin.ics")
