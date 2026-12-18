# Alcovia tools

Eight tools that an AI assistant can call for teens, parents and coaches, served over
HTTP. Python 3.12, FastAPI and one server process. The supplied data is in `data/`.

## Run it

```bash
uv run --locked python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
uv run --locked python -m pytest
```

`GET /tools` lists the tools. `POST /reset` restores the data and empties
`actions_log.jsonl`. Expected refusals use HTTP 200 with `ok=false`. Storage failures return a server error.

## What I found in the data

| Found | What the service does |
|---|---|
| S057 appears twice, identical | Keeps one. Conflicting copies would stop startup |
| L006, L023, L042 use DD/MM/YYYY | Reads both formats, returns ISO dates |
| L010 is stored under `st003` | Counts it as ST003 |
| S007 and S008 are in UTC | Compares real instants, returns India time |
| S006 is "scheduled" but already past | Never upcoming, cannot be moved |
| F002 and F003 have newer versions | Returns only F017 and F018 |
| F020 and F021 are internal | Shown to coaches only |
| S010 and S012 have unsafe internal notes | `internal_note` is never returned to anyone |
| ST015 has no roadmap | `not_found`, while empty lists stay empty lists |
| ST002's roadmap and log L057 disagree | Each tool returns its own dated record |

## Decisions

- **Access** is decided in `app/permissions.py`, from the student's record. A student
  who does not exist gets the same `forbidden` as another family's student.
- **Output** models list the allowed fields, so new private fields stay private.
- **Moving a session** follows F017 and F016: 12 hours' notice before the current start,
  3 successful moves per student per month whoever asks, and nothing from 30 December to
  3 January. The student and the mentor must both be free. We check the whole booking interval.
- **A new time without a UTC offset** is `needs_clarification`. I do not guess.
- **FAQ search** matches words, not meaning. It returns nothing when an entry covers half
  or less of the question, unless a word points to only one entry.
- **Two students matching one name** are both returned, so the assistant can ask.

## Limits

- Changes live in memory. A restart brings back the original data but keeps the log, so
  call `POST /reset` after restarting.
- One lock handles one call at a time. Run a single server process.
- `POST /reset` has no login. It is for local testing only.
