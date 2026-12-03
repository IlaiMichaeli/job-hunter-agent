Run the daily job search.

1. Copy `data/seen-jobs.md` to `data/seen-jobs.pre-run.md`.
2. Run the job-hunter agent and wait until its ledger has no `pending` rows.
3. Remove anything that appears in the pre-run snapshot.
4. Email only the new positions and the coverage table to RECIPIENT_EMAIL from `.env`, and to nobody else. If there are none, say so.

Do not apply to any job.
