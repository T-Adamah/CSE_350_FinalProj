# Database Operations and Recovery

This runbook applies to both local MySQL and the hosted attendance database. Provider backup features and retention depend on the selected plan; verify the settings in the provider console rather than assuming backups are enabled.

## Before deploying a schema change

1. Confirm which database the service uses (`qr_attendance` locally or the configured hosted database).
2. Take a provider snapshot or logical backup and confirm that it completed.
3. Apply the migration to a staging/copy database first when available.
4. Run `add_rate_limits_and_audit.sql` once on an existing database before deploying Version 1.2. The application fails closed on rate-limited actions if the rate-limit table is absent.
5. Deploy and verify `/health`, instructor login, a test session, QR check-in, attendance history, and CSV export.

The migration creates the shared request-limit and developer-audit tables and reporting indexes. It is intended to be run once. Confirm index names before running it; do not rerun it blindly.

## Backups

- Enable automated snapshots and point-in-time recovery in the managed database provider if available. Set a retention period that meets the team's recovery needs.
- Keep a separate encrypted logical backup for important releases or before migrations. Restrict access to the backup and never commit it to the repository.
- A local logical backup can be made with MySQL Workbench's **Data Export** wizard or `mysqldump`. Use a protected MySQL option file or another credential-safe method; do not put database passwords directly in shell history or command arguments.
- Record the backup date, database name, and schema/code version without recording credentials.

## Restore test

At least before relying on the service for real attendance, restore a recent backup into a separate temporary database. Verify that instructors, courses, sessions, QR status, and attendance rows are present and that the application can query the restored copy. Do not test restoration by overwriting the live database.

## Monitoring and response

- Configure the hosting platform's web-service health check to call `/health`. `200` means a simple database query succeeded and required Version 1.2 rate-limit/audit tables exist; `503` means readiness failed. This endpoint does not test the full attendance workflow.
- Review application and database-provider logs/metrics for connection failures, query errors, elevated request volume, and storage growth.
- Set an audit-log retention policy appropriate to the organization; the application displays only the latest 100 actions, but does not automatically purge older audit rows.
- Configure hosting-provider edge/WAF protections in addition to the application rate limits. The application limits are endpoint/IP controls, not DDoS protection.
- Before a live class, do a smoke test with a designated test session and a test student ID. Confirm the dashboard and export, then remove test records only through an approved process.
- If an incident occurs, preserve relevant logs, stop further destructive maintenance actions, and restore only after confirming the target database and recovery point with the project owner.

## Current gaps

This repository cannot enable the provider's snapshots, alerts, WAF, or retention settings because those are account-level controls. A local passing test suite verifies application behavior, not provider configuration, a successful restore, or uptime monitoring. Track those checks for each deployment environment.
