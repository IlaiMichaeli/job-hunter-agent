# Job hunter agent

I built this to find early career jobs in the roles and cities I care about. It collects postings from company job boards, stores them in SQLite, checks the quality of what it collected, and uses an AI agent to investigate sources that break.

## What it does

1. Reads the public job board APIs of Greenhouse, Lever and Ashby for the companies listed in `config/companies.yaml`, including job descriptions.
2. Optionally reads the Job Space MCP server as one more source, if you have a key for it.
3. Normalizes every posting into one schema: company, title, location, seniority, url, posted_date, external_id, source, years_required.
4. Marks which postings are in scope, using the rules in `config/filters.yaml`.
5. Writes everything to SQLite. A posting I have seen before is updated, not duplicated.
6. Runs SQL quality checks and writes a Markdown report for the run.
7. An agent layer (`CLAUDE.md`, used with Claude Code) reads the checks and sends one sub agent to diagnose each failing source. It proposes a fix and waits for my approval.

```mermaid
flowchart LR
    S[Sources: Greenhouse, Lever, Ashby] --> E[extract]
    J[Job Space MCP, optional] --> E
    E --> T[transform]
    T --> D[(SQLite)]
    D --> C[checks]
    C --> R[report]
    R --> A[agent triage]
    A -. proposed config fix, approved by me .-> S
```

## Filtering rules

A posting is in scope only when all of these are true. Everything is configured in `config/filters.yaml`, which stays on your machine. The committed `config/filters.example.yaml` has the same structure with made up values.

| Rule | Detail |
|---|---|
| Location | The location text matches one of the configured cities |
| Role | The title matches one of the configured role patterns |
| Not hardware | Titles with hardware, board design, mechanical, manufacturing or PCB are excluded |
| Level | Student, junior, or no level named. Titles with Senior, Sr, Lead, Principal, Staff, Head, Director, Experienced or a level number such as II or III are excluded |
| Experience | Excluded when the description requires 2 or more years |

The experience rule reads phrases such as "3+ years", "at least 2 years", "2 to 4 years" and the Hebrew equivalents. For a range it takes the lower number. When a description lists several requirements it takes the highest. Lines marked as optional or "an advantage" are ignored, and so are sentences about the company's own history or about years left in a degree. The result is stored in `postings.years_required`.

## Layout

| Folder | What is in it |
|---|---|
| `config/` | `companies.yaml`, plus `filters.example.yaml` and `jobspace.example.yaml`. Your own `filters.yaml` and `jobspace.yaml` go here and are ignored by git |
| `extract/` | One module per source, plus the shared HTTP code with timeouts and retries |
| `transform/` | Normalization, experience extraction, URL repair and filtering |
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
| `postings` | posting_id, source_id, external_id, company, title, location, seniority, url, posted_date, years_required, source_url, first_seen_run, last_seen_run, in_scope |
| `run_source_stats` | run_id, source_id, status, found, in_scope_count, years_excluded, error_type, error_detail |

`postings` has `UNIQUE (source_id, external_id)`. When the same posting shows up again, `last_seen_run` moves forward and `first_seen_run` stays, so "new in this run" is simply `first_seen_run = run_id`.

`years_excluded` counts postings that matched every other rule and were dropped only because of the experience requirement. `source_url` is filled only when the source sent a broken URL that was replaced.

## Checks

| Check | What it catches |
|---|---|
| Missing posted_date | Sources that do not say when a job was posted |
| Bad URL | Empty or malformed links, and unfilled placeholders such as `:title` or `{id}`. Shows whether each one was replaced |
| Cross source duplicates | Same company, title and location from more than one source |
| Found count drop | A source that returned less than half of its previous successful run (only when that was 5 or more) |
| Failed sources | Sources that could not be read, with the error type |

When a URL is broken, the pipeline builds one from the ATS's own job board using the board ID and job ID. For Greenhouse it uses the embedded application page, because the normal job page can redirect back to the company site that produced the broken link.

The analysis queries cover postings per source per run, new postings per run, posting freshness, in scope rate by source, failure rate by source over time, and each source compared with its previous run using the `LAG` window function.

## Retries and failures

Every request has a timeout (20 seconds for job boards, 30 for Job Space). HTTP 429 and 5xx responses, timeouts and connection errors are retried up to 4 attempts, waiting 1, 2 and 4 seconds, or whatever `Retry-After` asks for (capped at 60). Other errors are not retried. A source that still fails is recorded in `run_source_stats` and the run carries on.

## How to run it

I run this on Python 3.14. In PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item config\filters.example.yaml config\filters.yaml
Copy-Item config\jobspace.example.yaml config\jobspace.yaml
python -m pipeline run
python -m pipeline analyze
python -m pytest
```

Edit the two copies to set your own criteria. The pipeline loads `config/filters.yaml` if it exists and `config/filters.example.yaml` if it does not, and logs which one it used. `jobspace.yaml` works the same way. Tests use only the example files.

The database goes to `data/jobs.db` and reports go to `reports/`. Both are ignored by git. You can change the database path with `--db` or the `JOB_HUNTER_DB` variable.

`python -m pipeline triage` lists the failing sources of the latest run as JSON. For the agent layer, open this folder in Claude Code and ask it to run the pipeline. It follows `CLAUDE.md`.

### Optional: Job Space

Job Space is not required. When JOBSPACE_API_KEY is set, `python -m pipeline run` also loads Job Space. Without it, Job Space is skipped. Skipping is logged and the run still succeeds.

To use it, copy `.env.example` to `.env` and put your own key after `JOBSPACE_API_KEY=`. The `.env` file is ignored by git. The key is sent only to the Job Space server and is never logged or stored in the database. The searches are in `config/jobspace.yaml`, or the example file if you have none.

## Tests and CI

The tests mock every HTTP call. GitHub Actions (`.github/workflows/tests.yml`) runs them on every push. The workflow gets no secrets and makes no live API calls.

## Example triage session

This happened in a test where I broke one board ID on purpose, in a temporary copy of the project. The company name and board IDs are replaced with placeholders. Everything else is what the sub agent reported.

`python -m pipeline triage` listed one failing source:

```json
{"source": "Company A", "ats": "greenhouse", "board_id": "company-a",
 "error_type": "http_404", "check": "failed_sources"}
```

The sub agent's diagnosis:

| Field | Result |
|---|---|
| Cause | Wrong `board_id`. The board answers without the hyphen. It could not tell whether the board was renamed or the ID was wrong from the start |
| Evidence | The configured ID returned 404 for the job list and for the board. `companya` returned 200 with 122 postings, all under the company's name. Other spellings, both Lever hosts and Ashby returned 404. The response shape still matched the extractor |
| Confidence | High that `companya` is the right board |

Proposed change, not applied until I approve it:

```diff
-  - {name: "Company A", board_id: "company-a"}
+  - {name: "Company A", board_id: "companya"}
```

It also pointed out two side effects: the corrected ID becomes a new row in `sources`, and the company's older postings will count as new on the next run.

## Sample output

This is fake data.

```text
# Run 2

Sources: 2 queried, 1 ok, 1 failed. Postings: 2 collected, 1 in scope, 1 excluded only for years of experience. Job Space was not included (no JOBSPACE_API_KEY).

## New in-scope postings

| company           | title                   | location | seniority | years_required | posted_date |
|-------------------|-------------------------|----------|-----------|----------------|-------------|
| Example Analytics | Support Engineer Student | Berlin   | student   |                | 2026-01-05  |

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

* Experience extraction is pattern matching. Unusual phrasing can be missed, and a posting with no stated number is kept.
* The level and role rules read the title only, so a role that is senior in practice but not in its title relies on the experience rule.
* Job Space descriptions are fetched only for postings that already pass the other rules, and the server shortens long ones.
* Job Space titles are not always clean (some carry page text such as "Full-time Apply Now"), and one job can appear once per city.
* Job Space postings can overlap with the ATS sources. The duplicate check only matches when company, title and location are written the same way.

## Data sources and terms

This is a personal project. It reads published job postings, once per run, with a pause between companies, and it does not publish the collected data. What I found when I looked in December 2026:

| API | What the provider says | My reading |
|---|---|---|
| [Lever](https://github.com/lever/postings-api/blob/master/README.md) | Published postings are publicly viewable and may be scraped by third parties. robots.txt allows access with a 1 second crawl delay | Fine |
| [Greenhouse](https://developers.greenhouse.io/job-board.html) | Meant for companies building career pages. Reading needs no key, requests may be rate limited | No ban found for reading, no explicit permission for third parties either |
| [Ashby](https://developers.ashbyhq.com/docs/public-job-posting-api) | Describes the API as a way to get your own organization's postings | No ban found, no explicit permission for third parties either |

I removed SmartRecruiters because `api.smartrecruiters.com/robots.txt` disallows all agents except LinkedInBot. Job Space is used only with your own account and key, under its own terms.

This is not legal advice, and terms change. Check them yourself before running it.
