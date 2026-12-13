"""Read-only coverage receipt for a synthetic paged thread export."""
import argparse
from collections import defaultdict
import json
import sys


def obj(value, keys, where):
    if type(value) is not dict or set(value) != set(keys.split()):
        raise ValueError(f"{where}: expected fields {keys}")
    return value


def integer(value, where, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{where}: expected integer >= {minimum}")
    return value


def string(value, where):
    if type(value) is not str or not value.strip():
        raise ValueError(f"{where}: expected nonblank string")
    return value


def reject_duplicate_keys(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError(f"duplicate JSON key: {key}")
        data[key] = value
    return data


def receipt(data):
    data = obj(data, "thread snapshot last_seen head pages", "fixture")
    thread = string(data["thread"], "thread")
    snapshot = string(data["snapshot"], "snapshot")
    last_seen = integer(data["last_seen"], "last_seen")
    head = integer(data["head"], "head", last_seen)
    if head - last_seen > 10000:
        raise ValueError("window may cover at most 10000 events")
    if type(data["pages"]) is not list:
        raise ValueError("pages: expected array")
    observed = defaultdict(set)
    position_by_id = defaultdict(set)
    ignored_pages = 0
    repeats = 0
    outside = 0
    for page in data["pages"]:
        page = obj(page, "thread snapshot events", "page")
        page_thread = string(page["thread"], "page.thread")
        page_snapshot = string(page["snapshot"], "page.snapshot")
        if type(page["events"]) is not list:
            raise ValueError("page.events: expected array")
        authoritative = page_thread == thread and page_snapshot == snapshot
        if not authoritative:
            ignored_pages += 1
        for item in page["events"]:
            item = obj(item, "seq id body", "event")
            seq = integer(item["seq"], "event.seq", 1)
            ident = string(item["id"], "event.id")
            body = string(item["body"], "event.body")
            if not authoritative:
                continue
            # Safe overlap with a previously seen page is not part of this receipt.
            if seq <= last_seen:
                outside += 1
                continue
            # A page for this pinned snapshot cannot validly be beyond its head.
            position_by_id[ident].add(seq)
            key = (ident, body)
            repeats += key in observed[seq]
            observed[seq].add(key)
    expected = set(range(last_seen + 1, head + 1))
    conflicts = {seq for seq, entries in observed.items() if len(entries) > 1}
    for indexes in position_by_id.values():
        if len(indexes) > 1:
            conflicts.update(indexes)
    beyond_head = set(observed) - expected
    missing = expected - set(observed)
    covered = expected & (set(observed) - conflicts)
    return {
        "status": "HOLD" if missing or conflicts or beyond_head or ignored_pages else "READY",
        "thread": thread,
        "snapshot": snapshot,
        "covered": sorted(covered),
        "missing": sorted(missing),
        "conflict": sorted(conflicts),
        "beyond_head": sorted(beyond_head),
        "foreign_pages_ignored": ignored_pages,
        "duplicates_ignored": repeats,
        "old_rows_ignored": outside,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture")
    args = parser.parse_args(argv)
    try:
        with open(args.fixture, encoding="utf-8") as f:
            report = receipt(json.load(f, object_pairs_hook=reject_duplicate_keys))
    except (ValueError, OSError, RecursionError) as exc:
        print(f"Invalid fixture: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True))
    return int(report["status"] == "HOLD")


if __name__ == "__main__":
    raise SystemExit(main())
