"""
logger.py
─────────
Handles all persistent storage:
  • SQLite  – primary log (write-ahead, fast inserts)
  • CSV     – human-readable export flushed periodically and on exit
"""

import csv
import logging
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


# ── Data record ──────────────────────────────────────────────────────────────

@dataclass
class LogEntry:
    timestamp:    str          # ISO-8601 UTC
    lat:          float
    lon:          float
    alt_m:        Optional[float]
    speed_kmh:    Optional[float]
    bearing_deg:  Optional[float]
    accuracy_m:   Optional[float]
    rssi_dbfs:    float
    freq_hz:      int
    gain:         str
    gps_valid:    bool
    notes:        str = ""


CSV_FIELDS = [
    "timestamp", "lat", "lon", "alt_m", "speed_kmh",
    "bearing_deg", "accuracy_m", "rssi_dbfs",
    "freq_hz", "gain", "gps_valid", "notes",
]


# ── CoverageLogger ────────────────────────────────────────────────────────────

class CoverageLogger:

    def __init__(self, db_path: str, csv_path: str):
        self.db_path  = db_path
        self.csv_path = csv_path
        self._conn    = None
        self._pending_csv: list[LogEntry] = []  # entries not yet in CSV
        self._total   = 0

    # ── Lifecycle ────────────────────────────────────────────────────────────

    def open(self):
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS coverage (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp    TEXT    NOT NULL,
                lat          REAL    NOT NULL,
                lon          REAL    NOT NULL,
                alt_m        REAL,
                speed_kmh    REAL,
                bearing_deg  REAL,
                accuracy_m   REAL,
                rssi_dbfs    REAL    NOT NULL,
                freq_hz      INTEGER NOT NULL,
                gain         TEXT,
                gps_valid    INTEGER NOT NULL,
                notes        TEXT
            )
        """)
        self._conn.commit()
        logger.info(f"Database opened: {self.db_path}")

    def close(self):
        if self._conn:
            self._conn.close()
            logger.info("Database closed.")

    # ── Writing ──────────────────────────────────────────────────────────────

    def write(self, entry: LogEntry):
        """Insert one entry into SQLite and stage it for CSV."""
        if self._conn is None:
            return
        self._conn.execute("""
            INSERT INTO coverage
              (timestamp, lat, lon, alt_m, speed_kmh, bearing_deg, accuracy_m,
               rssi_dbfs, freq_hz, gain, gps_valid, notes)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            entry.timestamp, entry.lat, entry.lon, entry.alt_m,
            entry.speed_kmh, entry.bearing_deg, entry.accuracy_m,
            entry.rssi_dbfs, entry.freq_hz, entry.gain,
            1 if entry.gps_valid else 0, entry.notes,
        ))
        self._conn.commit()
        self._pending_csv.append(entry)
        self._total += 1

    # ── CSV export ───────────────────────────────────────────────────────────

    def flush_csv(self):
        """Append pending entries to the CSV file."""
        if not self._pending_csv:
            return
        path   = Path(self.csv_path)
        is_new = not path.exists() or path.stat().st_size == 0

        with open(path, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
            if is_new:
                writer.writeheader()
            for e in self._pending_csv:
                writer.writerow({
                    "timestamp":   e.timestamp,
                    "lat":         e.lat,
                    "lon":         e.lon,
                    "alt_m":       e.alt_m,
                    "speed_kmh":   e.speed_kmh,
                    "bearing_deg": e.bearing_deg,
                    "accuracy_m":  e.accuracy_m,
                    "rssi_dbfs":   round(e.rssi_dbfs, 2),
                    "freq_hz":     e.freq_hz,
                    "gain":        e.gain,
                    "gps_valid":   e.gps_valid,
                    "notes":       e.notes,
                })
        logger.debug(f"CSV flushed: {len(self._pending_csv)} entries → {self.csv_path}")
        self._pending_csv.clear()

    # ── Bulk read (for map rebuilds) ─────────────────────────────────────────

    def fetch_all(self) -> list[dict]:
        """Return all rows as a list of dicts (for map generation)."""
        if self._conn is None:
            return []
        cur = self._conn.execute("""
            SELECT timestamp, lat, lon, rssi_dbfs, gps_valid, freq_hz
            FROM coverage ORDER BY id
        """)
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]

    @property
    def total_entries(self) -> int:
        return self._total
