# Coverage Mapper
### RTL-SDR + GPS → Signal Coverage Heatmap

Maps signal strength (RSSI) against GPS coordinates in real time.
Outputs a live HTML map, a SQLite database, and a CSV log.

---

## Quick Start

### 1 – Install RTL-SDR drivers (Windows)

1. Download **Zadig** from https://zadig.akeo.ie/
2. Plug in your RTL-SDR V3
3. In Zadig: *Options → List All Devices*, select **Bulk-In, Interface (Interface 0)**
4. Install the **WinUSB** driver

### 2 – Install Python dependencies

```bash
pip install -r requirements.txt
```

> **Note:** `winsdk` is Windows-only. If you get an error on non-Windows machines,
> comment it out and use `GPS_SOURCE = "nmea"` or `"gpsd"` instead.

### 3 – Enable Windows Location Services

*Settings → Privacy → Location → Turn on for this device and for apps.*

### 4 – Configure

Edit `config.py`:

```python
CENTER_FREQUENCY_HZ = 100_000_000   # ← change to your target frequency
GAIN                = 'auto'        # or a number like 40
GPS_SOURCE          = "windows"     # windows | gpsd | nmea
```

### 5 – Run

```bash
python main.py
```

Open **`live_map.html`** in Chrome/Edge/Firefox — it auto-refreshes every 15 s.

Press **Ctrl+C** to end the session (CSV + final map are saved automatically).

---

## Output Files

| File | Description |
|---|---|
| `coverage_log.db` | SQLite database – all raw measurements |
| `coverage_log.csv` | CSV export – easy to open in Excel / QGIS |
| `live_map.html` | Interactive Leaflet map |
| `coverage_mapper.log` | Application log |

---

## Map Colours

| Colour | Signal Quality | Default Range |
|---|---|---|
| 🟢 Green | Excellent | ≥ −20 dBFS |
| 🟡 Light green | Good | ≥ −40 dBFS |
| 🟠 Orange | Fair | ≥ −55 dBFS |
| 🔴 Red | Poor | ≥ −70 dBFS |
| ⚫ Dark red | No Signal | < −70 dBFS |

Thresholds are fully adjustable in `config.py`.

---

## GPS Options

### Option A – Windows built-in GPS (recommended for laptops)
```python
GPS_SOURCE = "windows"
```
Uses the Windows Location API. Works with any GPS source Windows recognises
(built-in, Bluetooth, USB). Requires Location Services to be on.

### Option B – USB GPS dongle via NMEA serial
```python
GPS_SOURCE = "nmea"
NMEA_PORT  = "COM3"    # check Device Manager for your port
```

### Option C – gpsd daemon
```python
GPS_SOURCE = "gpsd"
```

---

## Architecture

```
RTL-SDR V3
    │  (USB)
    ▼
sdr_reader.py   → reads IQ samples → computes RSSI (dBFS)
                         │
gps_reader.py   → reads GPS fix    ─────────────────────┐
                                                         ▼
                                                    main.py loop
                                                         │
                                         ┌───────────────┴──────────────┐
                                         ▼                              ▼
                                    logger.py                    map_builder.py
                                  (SQLite + CSV)               (Folium HTML map)
```

---

## Post-Processing

### Load into pandas
```python
import pandas as pd
df = pd.read_csv("coverage_log.csv")
df = df[df["gps_valid"] == True]
print(df[["lat","lon","rssi_dbfs"]].describe())
```

### Load into QGIS
1. Layer → Add Layer → Add Delimited Text Layer
2. Select `coverage_log.csv`, set X=lon, Y=lat
3. Style by `rssi_dbfs` with a graduated colour ramp

### Load SQLite directly
```python
import sqlite3, pandas as pd
conn = sqlite3.connect("coverage_log.db")
df   = pd.read_sql("SELECT * FROM coverage WHERE gps_valid=1", conn)
```

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `No RTL-SDR device found` | Reinstall WinUSB driver via Zadig |
| `Failed to open RTL-SDR` | Another app (SDR#, GQRX) has the dongle open |
| `GPS: no fix` | Move to an area with open sky; wait 30–60 s for first fix |
| `Windows GPS init failed` | Enable Location Services + install `winsdk` |
| RSSI shows –100 dBFS | Antenna disconnected or frequency is off |

---

## Calibration Note

RSSI values are in **dBFS** (relative to the ADC's full scale), **not absolute dBm**.
This is perfectly valid for relative coverage mapping.

To convert to approximate dBm you need a calibration reference
(e.g. a known signal source at a measured distance).
The RTL-SDR V3's noise floor is approximately −120 to −130 dBm depending on gain and frequency.
