"""
main.py
───────
Coverage Mapper – Main Entry Point

Usage:
    python main.py

Press Ctrl+C to end the session. The CSV and final map are written on exit.
Open live_map.html in a browser while running — it auto-refreshes every 15 s.
"""

import logging
import signal
import sys
import time
from datetime import datetime, timezone

import config
from core.gps_reader        import create_gps
from core.sdr_reader        import SDRReader
from storage.logger         import CoverageLogger, LogEntry
from visualization.map_builder import build_map

# ── Logging setup ─────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s – %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("coverage_mapper.log", encoding="utf-8"),
    ],
)
log = logging.getLogger("main")


# ── Graceful shutdown ─────────────────────────────────────────────────────────

_running = True

def _handle_signal(sig, frame):
    global _running
    log.info("Shutdown signal received – finishing…")
    _running = False

signal.signal(signal.SIGINT,  _handle_signal)
signal.signal(signal.SIGTERM, _handle_signal)


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    global _running

    log.info("=" * 60)
    log.info("  Coverage Mapper  –  starting session")
    log.info(f"  Frequency : {config.CENTER_FREQUENCY_HZ / 1e6:.3f} MHz")
    log.info(f"  GPS source: {config.GPS_SOURCE}")
    log.info(f"  Database  : {config.DB_PATH}")
    log.info(f"  CSV       : {config.CSV_PATH}")
    log.info(f"  Live map  : {config.MAP_OUTPUT_PATH}")
    log.info("=" * 60)
    log.info("Open live_map.html in your browser. Press Ctrl+C to stop.")

    db  = CoverageLogger(config.DB_PATH, config.CSV_PATH)
    gps = create_gps(config)

    db.open()

    with SDRReader(config) as sdr:
        entry_count = 0

        while _running:
            loop_start = time.monotonic()

            # 1 ─ Read RSSI
            rssi = sdr.read_rssi()
            if rssi is None:
                log.warning("RSSI read failed – skipping sample.")
                time.sleep(config.MEASUREMENT_INTERVAL_SEC)
                continue

            # 2 ─ Read GPS
            fix = gps.get_fix()

            # 3 ─ Log entry
            entry = LogEntry(
                timestamp   = datetime.now(timezone.utc).isoformat(timespec="seconds"),
                lat         = fix.lat  if fix.valid else 0.0,
                lon         = fix.lon  if fix.valid else 0.0,
                alt_m       = fix.alt,
                speed_kmh   = fix.speed_kmh,
                bearing_deg = fix.bearing,
                accuracy_m  = fix.accuracy_m,
                rssi_dbfs   = rssi,
                freq_hz     = config.CENTER_FREQUENCY_HZ,
                gain        = str(config.GAIN),
                gps_valid   = fix.valid,
            )
            db.write(entry)
            entry_count += 1

            # 4 ─ Console status
            gps_str = (
                f"Lat={fix.lat:.5f}  Lon={fix.lon:.5f}"
                if fix.valid else "GPS: no fix"
            )
            log.info(
                f"[{entry_count:>5}]  "
                f"RSSI={rssi:+.1f} dBFS  |  {gps_str}"
            )

            # 5 ─ Periodic CSV flush
            if config.CSV_FLUSH_EVERY > 0 and entry_count % config.CSV_FLUSH_EVERY == 0:
                db.flush_csv()

            # 6 ─ Periodic map rebuild
            if entry_count % config.MAP_REFRESH_EVERY == 0:
                rows = db.fetch_all()
                build_map(rows, config, config.MAP_OUTPUT_PATH)

            # 7 ─ Sleep for the remainder of the interval
            elapsed = time.monotonic() - loop_start
            sleep_for = max(0.0, config.MEASUREMENT_INTERVAL_SEC - elapsed)
            if sleep_for > 0:
                time.sleep(sleep_for)

    # ── Session end ───────────────────────────────────────────────────────────
    log.info("─" * 60)
    log.info(f"Session ended. Total entries logged: {db.total_entries}")

    log.info("Flushing CSV…")
    db.flush_csv()

    log.info("Building final map…")
    build_map(db.fetch_all(), config, config.MAP_OUTPUT_PATH)

    gps.close()
    db.close()

    log.info(f"Done! Files saved:")
    log.info(f"  SQLite : {config.DB_PATH}")
    log.info(f"  CSV    : {config.CSV_PATH}")
    log.info(f"  Map    : {config.MAP_OUTPUT_PATH}")


if __name__ == "__main__":
    main()
