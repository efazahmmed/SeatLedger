"""Transactional event registration. One connection per command."""
import argparse
import sqlite3
from contextlib import contextmanager, closing

SCHEMA = """
CREATE TABLE IF NOT EXISTS events(
    name TEXT PRIMARY KEY, capacity INTEGER NOT NULL CHECK(capacity > 0));
CREATE TABLE IF NOT EXISTS bookings(
    ticket INTEGER PRIMARY KEY AUTOINCREMENT,
    event TEXT NOT NULL REFERENCES events(name),
    attendee TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('confirmed','waiting','cancelled')));
CREATE UNIQUE INDEX IF NOT EXISTS active_booking ON bookings(event, attendee)
    WHERE status != 'cancelled';
CREATE INDEX IF NOT EXISTS queue ON bookings(event,status,ticket);
CREATE TABLE IF NOT EXISTS history(
    seq INTEGER PRIMARY KEY, ticket INTEGER REFERENCES bookings(ticket),
    action TEXT NOT NULL, occurred TEXT DEFAULT CURRENT_TIMESTAMP);
"""

@contextmanager
def transaction(path):
    with closing(sqlite3.connect(path, timeout=10)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript(SCHEMA)
        with db:
            db.execute("BEGIN IMMEDIATE")
            yield db

def change(db, ticket, state):
    db.execute("UPDATE bookings SET status=? WHERE ticket=?", (state, ticket))
    db.execute("INSERT INTO history(ticket, action) VALUES(?,?)", (ticket,state))

def run(path, command, event, value=None):
    event = event.strip()
    if not event:
        raise ValueError("Event name required")
    with transaction(path) as db:
        if command == "create":
            db.execute("INSERT INTO events VALUES(?,?)", (event,int(value)))
            return "created"
        row = db.execute("SELECT capacity FROM events WHERE name=?", (event,)).fetchone()
        if not row:
            raise ValueError("Unknown event")
        if command == "roster":
            return db.execute("SELECT ticket,attendee,status FROM bookings WHERE event=? AND status!='cancelled' ORDER BY ticket",(event,)).fetchall()
        if command == "audit":
            return db.execute("SELECT h.seq,h.ticket,h.action,h.occurred FROM history h JOIN bookings b USING(ticket) WHERE b.event=? ORDER BY h.seq",(event,)).fetchall()
        if command not in ("join","cancel") or not value or not value.strip():
            raise ValueError("Supply a participant ID")
        person = value.strip().casefold()
        active = db.execute("SELECT ticket,status FROM bookings WHERE event=? AND attendee=? AND status!='cancelled'",(event,person)).fetchone()
        if command == "join":
            if active:
                return active
            count = db.execute("SELECT count(*) FROM bookings WHERE event=? AND status='confirmed'",(event,)).fetchone()[0]
            state = "confirmed" if count < row[0] else "waiting"
            ticket = db.execute("INSERT INTO bookings(event,attendee,status) VALUES(?,?,?)",(event,person,state)).lastrowid
            db.execute("INSERT INTO history(ticket,action) VALUES(?,?)",(ticket,state))
            return ticket,state
        if not active:
            raise ValueError("No active booking")
        change(db, active[0], "cancelled")
        if active[1] == "confirmed":
            first = db.execute("SELECT ticket FROM bookings WHERE event=? AND status='waiting' ORDER BY ticket LIMIT 1",(event,)).fetchone()
            if first:
                change(db, first[0], "confirmed")
                return "promoted", first[0]
        return "cancelled"

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="seats.db")
    parser.add_argument("command", choices=["create","join","cancel","roster","audit"])
    parser.add_argument("event")
    parser.add_argument("value", nargs="?")
    args = parser.parse_args()
    try:
        print(run(args.db,args.command,args.event,args.value))
    except (sqlite3.Error,ValueError,TypeError) as exc:
        parser.error(str(exc))
