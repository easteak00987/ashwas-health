# Ashwas recovery and clinical review

## Local recovery

On this PC, Windows Task Scheduler runs **Ashwas daily encrypted snapshot**
at 09:00 under the signed-in user. Missed runs are set to catch up and failures
retry three times at 20-minute intervals. Check Last Run Result (0 means success)
and timestamps under backend/backups/daily. Moving the checkout or changing
Windows accounts requires reinstalling the task.

From backend with the virtual environment active, run
`python -m app.db.snapshot --drill` for a fresh snapshot and temporary-table
reload. Each ordinary run verifies authenticated readback. Snapshots are
retained for 30 days with at least seven files preserved. This is intended
for the small demo database and holds the dump in memory.

Keep both ASHWAS_BACKUP_KEY and ASHWAS_FIELD_KEY from .env.privacy safe.
Losing them can make recovery impossible. Anyone with the keys and backup
can read the data. Copies on this PC cannot protect against loss of the PC.

The snapshot covers Ashwas table data and visible sequence values only.
For disaster recovery prepare a separate isolated PostgreSQL instance with
matching migrations in ashwas, empty application tables, and no active workers.
Do not seed it. Keep the migrations' alembic_version row. With psql configured
for that empty clone, use a binary-safe pipe (e.g. cmd.exe from backend)
after confirming the target host and database.

~~~bat
.venv\Scripts\python.exe -m app.db.snapshot --export backups\daily\FILE.enc | psql -X -v ON_ERROR_STOP=1
~~~

Confirm both exit statuses, row counts, foreign keys, sequence positions and
field decryption before considering any cutover. The temporary drill skips
foreign keys and sequences. A backup is not a synchronized standby.

## Clinician review

Run `python -m app.ai.review` from backend. Use only synthetic inputs.
Give the registered clinician 1-independent.csv first. Collect their decisions
before sharing 2-comparison.csv. Record corrections and adjudicate disagreements,
especially under-triage and unsafe replies. Include the rule files, source
guidelines and manifest in review. Re-test corrections and independently
evaluate unseen cases and the actual deployed model and user flows.
Keep reviewer identity, qualifications, dated approval, scope and version
privately. Reopen review after changes. This export never grants approval.
