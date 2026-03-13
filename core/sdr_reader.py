"""
sdr_reader.py
─────────────
Wraps pyrtlsdr to open the RTL-SDR dongle, read IQ samples,
and return an RSSI value in dBFS (decibels below full scale).

Formula:
    power = mean(I² + Q²)
    RSSI_dBFS = 10 * log10(power)

This is a *relative* power figure — sufficient for coverage mapping.
For absolute dBm you would need a calibration reference.
"""

import os
import sys
import numpy as np
import logging

# Python 3.8+ on Windows no longer searches CWD for DLLs.
# Add the project root directory (one level up from core/) so that
# rtlsdr.dll (and any of its dependencies) can be found.
if sys.platform == "win32":
    _dll_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.add_dll_directory(_dll_dir)

from rtlsdr import RtlSdr

logger = logging.getLogger(__name__)


class SDRReader:
    def __init__(self, cfg):
        self.cfg = cfg
        self.sdr = None

    # ── Lifecycle ────────────────────────────────────────────────────────────

    def open(self):
        """Open and configure the RTL-SDR device."""
        try:
            self.sdr = RtlSdr(device_index=self.cfg.DEVICE_INDEX)
            self.sdr.sample_rate        = self.cfg.SAMPLE_RATE_HZ
            self.sdr.center_freq        = self.cfg.CENTER_FREQUENCY_HZ
            self.sdr.gain               = self.cfg.GAIN
            logger.info(
                f"RTL-SDR opened: {self.cfg.CENTER_FREQUENCY_HZ / 1e6:.3f} MHz  "
                f"SR={self.cfg.SAMPLE_RATE_HZ / 1e6:.1f} MSPS  "
                f"Gain={self.cfg.GAIN}"
            )
        except Exception as e:
            logger.error(f"Failed to open RTL-SDR: {e}")
            raise

    def close(self):
        """Release the device."""
        if self.sdr:
            try:
                self.sdr.close()
                logger.info("RTL-SDR closed.")
            except Exception:
                pass
            self.sdr = None

    # ── Measurement ──────────────────────────────────────────────────────────

    def read_rssi(self) -> float | None:
        """
        Read one block of IQ samples and return RSSI in dBFS.
        Returns None on error.
        """
        if self.sdr is None:
            logger.warning("SDR not open.")
            return None
        try:
            # read_samples returns complex64 numpy array (I + jQ, range ±1)
            samples = self.sdr.read_samples(self.cfg.SAMPLES_PER_READ)
            power   = np.mean(np.abs(samples) ** 2)

            if power <= 0:
                return -100.0   # absolute silence / floor

            rssi_dbfs = 10.0 * np.log10(power)
            return float(rssi_dbfs)

        except Exception as e:
            logger.error(f"SDR read error: {e}")
            return None

    # ── Context manager support ───────────────────────────────────────────────

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, *_):
        self.close()
