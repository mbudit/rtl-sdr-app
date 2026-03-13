"""
gps_reader.py
─────────────
Provides GPS fixes from three possible sources, selected via config:

  "windows"  – Windows Sensor / Location API  (built-in laptop GPS or
                any Windows-recognised GPS receiver)
  "gpsd"     – gpsd daemon  (Linux / cross-platform USB GPS)
  "nmea"     – Direct NMEA serial port  (USB GPS dongle, no daemon needed)

All three return a GpsFix namedtuple:
    lat, lon   – decimal degrees  (float)
    alt        – metres above sea level (float or None)
    speed_kmh  – km/h (float or None)
    bearing    – degrees true (float or None)
    accuracy_m – estimated horizontal accuracy in metres (float or None)
    timestamp  – UTC datetime
    valid      – bool  (False if no fix yet)
"""

import logging
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class GpsFix:
    lat:        Optional[float] = None
    lon:        Optional[float] = None
    alt:        Optional[float] = None
    speed_kmh:  Optional[float] = None
    bearing:    Optional[float] = None
    accuracy_m: Optional[float] = None
    timestamp:  datetime        = field(default_factory=lambda: datetime.now(timezone.utc))
    valid:      bool            = False


# ══════════════════════════════════════════════════════════════════════════════
#  Windows Location API
# ══════════════════════════════════════════════════════════════════════════════

class WindowsGPS:
    """
    Uses the Windows.Devices.Geolocation WinRT API via the
    winsdk (or winrt) Python package.

    Install:  pip install winsdk
    """

    def __init__(self):
        self._locator = None
        self._ready   = False
        self._init()

    def _init(self):
        try:
            # winsdk exposes WinRT APIs
            from winsdk.windows.devices.geolocation import Geolocator, PositionStatus
            import asyncio

            self._asyncio  = asyncio
            self._Geolocator = Geolocator
            self._locator  = Geolocator()
            # Desired accuracy: High (GPS-level)
            self._locator.desired_accuracy_in_meters = 5
            self._ready    = True
            logger.info("Windows GPS (WinRT) initialised.")
        except Exception as e:
            logger.error(
                f"Windows GPS init failed: {e}\n"
                "  → Install: pip install winsdk\n"
                "  → Make sure 'Location' is ON in Windows Settings > Privacy > Location"
            )

    def get_fix(self) -> GpsFix:
        if not self._ready:
            return GpsFix()
        try:
            import asyncio

            async def _get():
                pos = await self._locator.get_geoposition_async()
                return pos

            # Run inside existing loop or create one
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    import concurrent.futures
                    with concurrent.futures.ThreadPoolExecutor() as pool:
                        pos = loop.run_in_executor(pool, asyncio.run, _get())
                else:
                    pos = loop.run_until_complete(_get())
            except RuntimeError:
                pos = asyncio.run(_get())

            coord = pos.coordinate
            return GpsFix(
                lat        = coord.latitude,
                lon        = coord.longitude,
                alt        = coord.altitude if not math.isnan(coord.altitude) else None,
                speed_kmh  = coord.speed * 3.6 if coord.speed and not math.isnan(coord.speed) else None,
                bearing    = coord.heading if coord.heading and not math.isnan(coord.heading) else None,
                accuracy_m = coord.accuracy,
                timestamp  = datetime.now(timezone.utc),
                valid      = True,
            )
        except Exception as e:
            logger.debug(f"Windows GPS read error: {e}")
            return GpsFix()

    def close(self):
        pass


# ══════════════════════════════════════════════════════════════════════════════
#  gpsd backend
# ══════════════════════════════════════════════════════════════════════════════

class GpsdGPS:
    """
    Connects to a running gpsd daemon.
    Install: pip install gpsd-py3
    """

    def __init__(self):
        try:
            import gpsd
            gpsd.connect()
            self._gpsd  = gpsd
            self._ready = True
            logger.info("gpsd GPS connected.")
        except Exception as e:
            logger.error(f"gpsd init failed: {e}  →  pip install gpsd-py3")
            self._ready = False

    def get_fix(self) -> GpsFix:
        if not self._ready:
            return GpsFix()
        try:
            packet = self._gpsd.get_current()
            if packet.mode < 2:
                return GpsFix()          # no fix yet
            return GpsFix(
                lat        = packet.lat,
                lon        = packet.lon,
                alt        = getattr(packet, 'alt',  None),
                speed_kmh  = packet.hspeed * 3.6 if hasattr(packet, 'hspeed') else None,
                bearing    = getattr(packet, 'track', None),
                accuracy_m = getattr(packet, 'error', {}).get('x', None),
                timestamp  = datetime.now(timezone.utc),
                valid      = True,
            )
        except Exception as e:
            logger.debug(f"gpsd read error: {e}")
            return GpsFix()

    def close(self):
        pass


# ══════════════════════════════════════════════════════════════════════════════
#  Direct NMEA serial
# ══════════════════════════════════════════════════════════════════════════════

class NmeaGPS:
    """
    Reads NMEA 0183 sentences directly from a serial port.
    Install: pip install pyserial pynmea2
    """

    def __init__(self, port: str, baudrate: int = 9600):
        self._ser   = None
        self._ready = False
        try:
            import serial
            import pynmea2
            self._serial  = serial
            self._pynmea2 = pynmea2
            self._ser     = serial.Serial(port, baudrate, timeout=2)
            self._ready   = True
            logger.info(f"NMEA GPS opened on {port} @ {baudrate} baud.")
        except Exception as e:
            logger.error(f"NMEA GPS init failed: {e}  →  pip install pyserial pynmea2")

    def get_fix(self) -> GpsFix:
        if not self._ready or not self._ser:
            return GpsFix()
        try:
            # Read lines until we get a GGA or RMC sentence
            for _ in range(30):
                line = self._ser.readline().decode('ascii', errors='replace').strip()
                if not line.startswith('$'):
                    continue
                try:
                    msg = self._pynmea2.parse(line)
                except self._pynmea2.ParseError:
                    continue

                if isinstance(msg, self._pynmea2.types.talker.GGA):
                    if msg.gps_qual == 0:
                        return GpsFix()
                    return GpsFix(
                        lat        = msg.latitude,
                        lon        = msg.longitude,
                        alt        = float(msg.altitude) if msg.altitude else None,
                        accuracy_m = float(msg.horizontal_dil) if msg.horizontal_dil else None,
                        timestamp  = datetime.now(timezone.utc),
                        valid      = True,
                    )

                if isinstance(msg, self._pynmea2.types.talker.RMC):
                    if not msg.status == 'A':
                        return GpsFix()
                    return GpsFix(
                        lat       = msg.latitude,
                        lon       = msg.longitude,
                        speed_kmh = msg.spd_over_grnd * 1.852 if msg.spd_over_grnd else None,
                        bearing   = float(msg.true_course) if msg.true_course else None,
                        timestamp = datetime.now(timezone.utc),
                        valid     = True,
                    )
        except Exception as e:
            logger.debug(f"NMEA read error: {e}")
        return GpsFix()

    def close(self):
        if self._ser:
            try:
                self._ser.close()
            except Exception:
                pass


# ══════════════════════════════════════════════════════════════════════════════
#  Factory
# ══════════════════════════════════════════════════════════════════════════════

def create_gps(cfg) -> WindowsGPS | GpsdGPS | NmeaGPS:
    """Return the appropriate GPS backend based on config."""
    source = cfg.GPS_SOURCE.lower()
    if source == "windows":
        return WindowsGPS()
    elif source == "gpsd":
        return GpsdGPS()
    elif source == "nmea":
        return NmeaGPS(cfg.NMEA_PORT, cfg.NMEA_BAUDRATE)
    else:
        raise ValueError(f"Unknown GPS_SOURCE '{cfg.GPS_SOURCE}'. Choose: windows | gpsd | nmea")
