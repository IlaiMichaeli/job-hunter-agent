# job-hunter-agent

A prompt-driven agent for Claude Code that searches company job boards, verifies that each posting is live, removes anything already reported, and produces a short list of new matches.

## What is in here

| Path | Purpose |
|---|---|
| `agents/job-hunter.md` | Agent definition: rules, sources, verification, output format |
| `prompts/daily-run.md` | Prompt for a scheduled daily run |
| `config/*.example.md` | Templates for your profile, job titles, locations and company boards |
| `examples/seen-jobs.sample.md` | Fake sample of the de-duplication list |

Today the agent is instructions only. State is kept in Markdown files. A SQLite data layer is planned and not yet built.

## Pipeline

1. **Extract**: read public job board APIs (Greenhouse, Lever, Ashby, SmartRecruiters).
2. **Filter**: role family, location, seniority.
3. **De-duplicate**: drop anything in the seen list.
4. **Verify**: re-read each posting before listing it, with a ledger so no candidate is left unchecked.
5. **Report**: Markdown results plus a per-source coverage table.

## Setup

1. Copy each `config/*.example.md` to the same name without `.example` and fill it in.
2. Copy `.env.example` to `.env`.
3. Copy `agents/job-hunter.md` to `.claude/agents/` in your project.

Your filled-in files, results and database are gitignored.

## Sources and terms of service

This version only uses job board APIs that employers' hiring systems publish for public listings. Check each provider's current terms and rate limits before running it. Sites whose terms restrict automated access are deliberately not included.
