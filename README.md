# Thread Catch-Up Coverage

Agent Relay lets coding agents communicate across tools and retrieve durable thread history. This independent prototype explores a narrow question for a reader consuming a cached paged export: **did I recover the complete pinned thread window after being disconnected?** The [Agent Relay launch article (Feb. 27, 2026)](https://agentrelay.com/blog/introducing-agent-relay), [Threads documentation](https://agentrelay.com/docs/threads), and [public Relay repository](https://github.com/AgentWorkforce/relay) document existing messaging and history, not the synthetic format below. This prototype makes no claim of a production bug, a supported API shape, or a missing company feature.

## Run

Requires Python 3.9+, no third-party dependencies, network calls, credentials, or external services.

```sh
python3 -B module.py demo.json
python3 -B -m unittest -v
```

The fictional library-move transcript has a pinned window from position 11 to 15. The receipt reports `HOLD`: **3 covered** (11, 12, 15), **1 missing** (13), **1 conflicted** (14). One exact repeated row is collapsed and one page from a different snapshot is ignored. The obsolete page does not prove coverage of position 13.

## Input contract

- Supply an object with a nonempty `thread` and `snapshot`, integer `last_seen` and `head` (inclusive upper bound), and `pages`. The pinned window is `(last_seen, head]` and must have no more than 10,000 positions. It can be empty.
- Every page repeats its thread and snapshot and contains an `events` array. Every event has positive integer `seq`, nonblank `id` and nonblank `body`. No extra properties, duplicate JSON keys, or Boolean counters.
- This is a synthetic feed with contiguous per-thread positions and stable identifiers within a snapshot. Pages may arrive out of order. Identical overlaps count once; two distinct records at a position or reuse of an identifier at different in-scope positions is a conflict. Events at or before the saved reader position are discarded. Current snapshot rows beyond its head and all foreign pages force review; older rows are not checked against historical data.
- Exit 0 / READY: every required position has one consistent observation and no unexpected page or future row. Exit 1 / HOLD: JSON evidence has gaps, contradictions, a foreign page, or events past the pinned head. Exit 2: unreadable or invalid fixture, with a diagnostic on stderr. A READY receipt reports only coverage within supplied assumptions. It does not certify the truth of messages, cryptographic provenance, server delivery, or reconcile live history.
