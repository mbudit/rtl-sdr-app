# ─────────────────────────────────────────────
#  Coverage Mapper – Configuration
# ─────────────────────────────────────────────

# ── SDR Settings ──────────────────────────────
CENTER_FREQUENCY_HZ = 100_000_000   # Target frequency in Hz (100 MHz FM example)
                                    # Change this to your signal's frequency
SAMPLE_RATE_HZ      = 2_400_000     # RTL-SDR sample rate (2.4 MSPS)
GAIN                = 'auto'        # RTL-SDR gain: 'auto' or a number like 40 (dB)
DEVICE_INDEX        = 0             # RTL-SDR device index (0 = first dongle)
SAMPLES_PER_READ    = 256 * 1024    # IQ samples per RSSI measurement
MEASUREMENT_INTERVAL_SEC = 1.0     # Seconds between each log entry

# ── GPS Settings ──────────────────────────────
# Options: "windows"  → Windows Sensor/Location API (built-in laptop GPS)
#          "gpsd"     → gpsd daemon (Linux / USB GPS dongle via gpsd)
#          "nmea"     → Direct NMEA serial (USB GPS dongle, no gpsd)
GPS_SOURCE = "windows"

# Only used when GPS_SOURCE = "nmea"
NMEA_PORT     = "COM3"   # Serial port of your GPS dongle (Windows: COM3, Linux: /dev/ttyUSB0)
NMEA_BAUDRATE = 9600

# ── Logging ───────────────────────────────────
DB_PATH  = "coverage_log.db"   # SQLite database file
CSV_PATH = "coverage_log.csv"  # CSV export path (written on session end + every N samples)
CSV_FLUSH_EVERY = 30           # Export CSV every N log entries (0 = only on exit)

# ── Live Map ──────────────────────────────────
MAP_OUTPUT_PATH     = "live_map.html"   # Open this file in a browser while running
MAP_REFRESH_EVERY   = 10               # Rebuild the map every N log entries
MAP_DEFAULT_LAT     = 14.5995          # Fallback map centre if GPS not yet acquired
MAP_DEFAULT_LON     = 120.9842

# ── RSSI Thresholds (dBFS) ────────────────────
# Used for colour-coding the map markers
RSSI_EXCELLENT =  -20   # ≥ this → green
RSSI_GOOD      =  -40   # ≥ this → yellow-green
RSSI_FAIR      =  -55   # ≥ this → orange
RSSI_POOR      =  -70   # ≥ this → red
                        # below RSSI_POOR → dark red / no signal
