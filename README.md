# Job hunter agent

I built this to find student and entry level product, project and data jobs between Netanya and Tel Aviv (including Petah Tikva). It collects postings from company job boards, stores them in SQLite, checks the quality of what it collected, and uses an AI agent to investigate sources that break.

## What it does

1. Reads the public job board APIs of Greenhouse, Lever, Ashby and SmartRecruiters for the companies listed in `config/companies.yaml`.
2. Normalizes every posting into one schema: company, title, location, seniority, url, posted_date, external_id, source.
3. Marks which postings are in scope, using the rules in `config/filters.yaml`.
4. Writes everything to SQLite. A posting I have seen before is updated, not duplicated.
5. Runs SQL quality checks and writes a Markdown report for the run.
6. An agent layer (`CLAUDE.md`, used with Claude Code) adds results from the Job Space MCP server, reads the checks, and sends one sub agent to diagnose each failing source. It proposes a fix and waits for my approval.

```mermaid
flowchart LR
    S[Sources: Greenhouse, Lever, Ashby, SmartRecruiters] --> E[extract]
    E --> T[transform]
    T --> D[(SQLite)]
    D --> C[checks]
    C --> R[report]
    R --> A[agent triage]
    J[Job Space MCP] --> T
    A -. proposed config fix, approved by me .-> S
```

## Layout

| Folder | What is in it |
|---|---|
| `config/` | Companies by ATS, and my filter rules |
| `extract/` | One module per ATS, plus the shared HTTP code with timeouts and retries |
| `transform/` | Normalization and filtering |
| `load/` | Schema and all database writes |
| `sql/checks/` | Quality checks that run after every run |
| `sql/analysis/` | Queries I use to look at the history |
| `pipeline/` | The command line entry point, the run loop and the report |
| `tests/` | pytest tests with no network access |

## Schema

| Table | Columns |
|---|---|
| `runs` | run_id, started_at, finished_at |
| `sources` | source_id, name, ats, board_id |
| `postings` | posting_id, source_id, external_id, company, title, location, seniority, url, posted_date, first_seen_run, last_seen_run, in_scope |
| `run_source_stats` | run_id, source_id, status, found, in_scope_count, error_type, error_detail |

`postings` has `UNIQUE (source_id, external_id)`. When the same posting shows up again, `last_seen_run` moves forward and `first_seen_run` stays, so "new in this run" is simply `first_seen_run = run_id`.

## Checks

| Check | What it catches |
|---|---|
| Missing posted_date | Sources that do not say when a job was posted |
| Bad URL | Empty or malformed links |
| Cross source duplicates | Same company, title and location from more than one source |
| Found count drop | A source that returned less than half of its previous successful run (only when that was 5 or more) |
| Failed sources | Sources that could not be read, with the error type |

The analysis queries cover postings per source per run, new postings per run, posting freshness, in scope rate by source, failure rate by source over time, and each source compared with its previous run using the `LAG` window function.

## Retries and failures

Every request has a 20 second timeout. HTTP 429 and 5xx responses, timeouts and connection errors are retried up to 4 attempts, waiting 1, 2 and 4 seconds, or whatever `Retry-After` asks for (capped at 60). Other errors are not retried. A source that still fails is recorded in `run_source_stats` and the run carries on.

## How to run it

You need Python 3.10 or newer. In PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m pipeline run
python -m pipeline analyze
python -m pytest
```

The database goes to `data/jobs.db` and reports go to `reports/`. Both are ignored by git. You can change the database path with `--db` or the `JOB_HUNTER_DB` variable.

Other commands:

* `python -m pipeline triage` lists the failing sources of the latest run as JSON.
* `python -m pipeline load-external data/jobspace.json` loads Job Space results into the latest run.

For the agent layer, open this folder in Claude Code with the Job Space MCP server connected and ask it to run the pipeline. It follows `CLAUDE.md`.

## Sample output

This is fake data.

```text
# Run 2

Sources: 2 queried, 1 ok, 1 failed. Postings: 2 collected, 2 in scope.

## New in-scope postings

| company           | title                   | location         | seniority | posted_date |
|-------------------|-------------------------|------------------|-----------|-------------|
| Example Analytics | Junior Data Analyst     | Tel Aviv, Israel | entry     | 2026-01-05  |
| Example Analytics | Product Manager Student | Herzliya         | student   |             |

### 04_found_count_drop (1 rows)

| source            | ats        | board_id         | previous_found | found |
|-------------------|------------|------------------|----------------|-------|
| Example Analytics | greenhouse | exampleanalytics | 7              | 2     |

### 05_failed_sources (1 rows)

| source          | ats   | board_id       | error_type |
|-----------------|-------|----------------|------------|
| Sample Robotics | lever | samplerobotics | http_404   |
```

## Limitations

* Filtering reads the job title and location only, not the description, so a "junior" title that asks for several years of experience still passes.
* A title with no level word (for example just "Data Analyst") counts as unspecified and is left out. Add `unspecified` to `accept_seniority` to include those.
* SmartRecruiters answers an unknown company with an empty list instead of an error. A renamed board there shows up as a count drop.
* Job Space postings can overlap with the ATS sources. The duplicate check only matches when company, title and location are written the same way.

## Data sources and terms

This is a personal project. It reads only public, unauthenticated job board endpoints, once per run, with a pause between companies, and it does not publish the collected data. What I found when I looked in December 2026:

| API | What the provider says | My reading |
|---|---|---|
| [Lever](https://github.com/lever/postings-api/blob/master/README.md) | Published postings are publicly viewable and may be scraped by third parties. robots.txt allows access with a 1 second crawl delay | Fine |
| [Greenhouse](https://developers.greenhouse.io/job-board.html) | Meant for companies building career pages. Reading needs no key, requests may be rate limited | No ban found for reading, no explicit permission for third parties either |
| [Ashby](https://developers.ashbyhq.com/docs/public-job-posting-api) | Describes the API as a way to get your own organization's postings | No ban found, no explicit permission for third parties either |
| [SmartRecruiters](https://developers.smartrecruiters.com/docs/posting-api) | Meant for customers building career sites. `api.smartrecruiters.com/robots.txt` disallows all agents except LinkedInBot | Doubtful. Remove the SmartRecruiters entries from `config/companies.yaml` if you want to be strict |

This is not legal advice, and terms change. Check them yourself before running it.
