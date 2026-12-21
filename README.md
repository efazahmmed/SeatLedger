# SeatLedger

A transactional registration and waitlist tool for a student club. If two volunteers register attendees at the same time on one computer, the last seat should go to exactly one person.

## Try it with Python 3.10+

No packages required. Run these commands in a fresh working directory containing ledger.py.

```sh
python ledger.py create lab 1
python ledger.py join lab a01
python ledger.py join lab a02
python ledger.py cancel lab a01
python ledger.py roster lab
python ledger.py audit lab
python -m unittest -v
```

Ticket 1 is cancelled and ticket 2 is promoted. The audit records both changes in sequence. Use `--db demo.db` before the command to choose a separate SQLite file. Use anonymous IDs, not student contact details.

## Why the transaction boundary matters

SQLite BEGIN IMMEDIATE reserves the write lock before the seat count is read. Two concurrent writers cannot both see an available seat. The partial unique index permits only one active ticket per event and normalized attendee. Retrying an active join returns the same ticket. Rejoining after cancellation creates a new queue position.

Cancellation, promotion and history writes commit together. Tests inject a failure midway through promotion and race 36 requests for one seat. Queue order is database insertion order, not wall-clock arrival.

This is a local operator tool. It has no authentication or network service. History is an application log, not tamper-proof storage. Keep database files off GitHub. For larger deployments, consider row-level locks in a server database.

MIT licensed.
