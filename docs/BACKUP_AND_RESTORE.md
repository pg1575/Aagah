# Backup and restore

## What to back up
- The user database: `/data/aagah.sqlite` (SQLite) or the Postgres database. Holds accounts, trips, contacts,
  check-ins, the warning log, reports, the notification and audit logs.
- `.env` and the VAPID private key (store in a password manager, not with the database backup).
Static data in the image needs no backup: it is rebuilt from `data/build/`.

## SQLite (default)
Safe online copy while the app runs (WAL mode):
```
docker exec <container> python -c "import sqlite3; s=sqlite3.connect('/data/aagah.sqlite'); d=sqlite3.connect('/data/backup.sqlite'); s.backup(d); d.close()"
docker cp <container>:/data/backup.sqlite ./aagah-$(date +%F).sqlite
```
Run daily (cron); keep 14 daily and 8 weekly copies; keep one copy off the server. Encrypt copies: they hold
personal data (emails, phone numbers, contacts).

## Restore
1. Stop the container.
2. Copy the backup to `/data/aagah.sqlite` on the volume (remove any `-wal`/`-shm` files next to it).
3. Start the container; `init_db` adds any newer tables or columns.
4. Check `/api/health`, sign in, open a trip.

## Test the restore
Once a month restore the latest backup into a scratch container and open `/admin`. A backup that has never
been restored is not a backup.
