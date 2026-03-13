"""
map_builder.py
──────────────
Generates a Folium-based HTML map from logged coverage data.
Markers are colour-coded by RSSI level. The file auto-refreshes
in the browser every 15 seconds so you can watch dots appear
while driving.
"""

import logging
from typing import Any

logger = logging.getLogger(__name__)


def _rssi_color(rssi: float, cfg) -> str:
    """Return a Leaflet/Folium colour string for a given RSSI dBFS value."""
    if rssi >= cfg.RSSI_EXCELLENT:
        return "green"
    elif rssi >= cfg.RSSI_GOOD:
        return "lightgreen"
    elif rssi >= cfg.RSSI_FAIR:
        return "orange"
    elif rssi >= cfg.RSSI_POOR:
        return "red"
    else:
        return "darkred"


def _rssi_label(rssi: float, cfg) -> str:
    if rssi >= cfg.RSSI_EXCELLENT:
        return "Excellent"
    elif rssi >= cfg.RSSI_GOOD:
        return "Good"
    elif rssi >= cfg.RSSI_FAIR:
        return "Fair"
    elif rssi >= cfg.RSSI_POOR:
        return "Poor"
    else:
        return "No Signal"


def build_map(rows: list[dict], cfg, output_path: str) -> None:
    """
    Build an HTML coverage map from a list of log row dicts.
    Adds an auto-refresh meta tag so the browser reloads every 15 s.
    """
    try:
        import folium
    except ImportError:
        logger.error("folium not installed.  pip install folium")
        return

    # ── Determine map centre ────────────────────────────────────────────────
    valid_rows = [r for r in rows if r.get("gps_valid")]
    if valid_rows:
        avg_lat = sum(r["lat"] for r in valid_rows) / len(valid_rows)
        avg_lon = sum(r["lon"] for r in valid_rows) / len(valid_rows)
    else:
        avg_lat = cfg.MAP_DEFAULT_LAT
        avg_lon = cfg.MAP_DEFAULT_LON

    fmap = folium.Map(
        location=[avg_lat, avg_lon],
        zoom_start=14,
        tiles="OpenStreetMap",
    )

    # ── Legend ──────────────────────────────────────────────────────────────
    legend_html = f"""
    <div style="
        position: fixed; bottom: 30px; left: 30px; z-index: 1000;
        background: white; padding: 12px 16px; border-radius: 8px;
        border: 1px solid #ccc; font-family: monospace; font-size: 13px;
        box-shadow: 2px 2px 6px rgba(0,0,0,.3);">
      <b>Coverage Mapper</b><br>
      <b>{cfg.CENTER_FREQUENCY_HZ / 1e6:.3f} MHz</b><br><br>
      <span style="color:green">●</span> Excellent (≥ {cfg.RSSI_EXCELLENT} dBFS)<br>
      <span style="color:lightgreen">●</span> Good &nbsp;&nbsp;&nbsp;(≥ {cfg.RSSI_GOOD} dBFS)<br>
      <span style="color:orange">●</span> Fair &nbsp;&nbsp;&nbsp;(≥ {cfg.RSSI_FAIR} dBFS)<br>
      <span style="color:red">●</span> Poor &nbsp;&nbsp;&nbsp;(≥ {cfg.RSSI_POOR} dBFS)<br>
      <span style="color:darkred">●</span> No Signal<br><br>
      <small>{len(rows)} points logged</small>
    </div>
    """
    fmap.get_root().html.add_child(folium.Element(legend_html))

    # ── Auto-refresh every 15 s ──────────────────────────────────────────────
    refresh_html = '<meta http-equiv="refresh" content="15">'
    fmap.get_root().html.add_child(folium.Element(refresh_html))

    # ── Plot markers ────────────────────────────────────────────────────────
    for row in rows:
        if not row.get("gps_valid"):
            continue
        rssi  = row["rssi_dbfs"]
        color = _rssi_color(rssi, cfg)
        label = _rssi_label(rssi, cfg)
        popup = (
            f"<b>{label}</b><br>"
            f"RSSI: {rssi:.1f} dBFS<br>"
            f"Lat: {row['lat']:.6f}<br>"
            f"Lon: {row['lon']:.6f}<br>"
            f"Freq: {row['freq_hz'] / 1e6:.3f} MHz<br>"
            f"Time: {row['timestamp']}"
        )
        folium.CircleMarker(
            location=[row["lat"], row["lon"]],
            radius=7,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.85,
            popup=folium.Popup(popup, max_width=220),
            tooltip=f"{rssi:.1f} dBFS",
        ).add_to(fmap)

    # ── Save ────────────────────────────────────────────────────────────────
    fmap.save(output_path)
    logger.debug(f"Map updated: {output_path}  ({len(rows)} total points)")
