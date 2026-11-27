import threading
import time
import collections
import serial
import serial.tools.list_ports
import pandas as pd
import numpy as np
from datetime import datetime

# Thread-safe deque to store recent samples (maxlen for 5 minutes @ 1 Hz = 300)
SAMPLE_BUFFER = collections.deque(maxlen=300)

_stop_event = threading.Event()
_thread = None

def list_serial_ports():
    """Return a list of available serial ports."""
    return [port.device for port in serial.tools.list_ports.comports()]

def _read_serial(port, baudrate, threshold):
    try:
        ser = serial.Serial(port, baudrate, timeout=1)
    except Exception as e:
        print(f"[SerialReader] Unable to open {port}@{baudrate}: {e}")
        return
    while not _stop_event.is_set():
        line = ser.readline().decode(errors='ignore').strip()
        if not line:
            continue
        # Expected format: voltage,current,power,pf,freq,energy
        parts = line.split(',')
        if len(parts) != 6:
            continue  # malformed
        try:
            voltage, current, power, pf, freq, energy = map(float, parts)
        except ValueError:
            continue  # NaN etc.
        if power < threshold:
            load = "No load"
        else:
            load = "Load"
        sample = {
            "timestamp": datetime.now(),
            "voltage": voltage,
            "current": current,
            "power": power,
            "pf": pf,
            "freq": freq,
            "energy": energy,
            "load": load,
            "source": "REAL",
        }
        SAMPLE_BUFFER.append(sample)
    ser.close()

def start(port, baudrate=115200, threshold=2.0):
    global _thread, _stop_event
    if _thread and _thread.is_alive():
        return
    _stop_event.clear()
    _thread = threading.Thread(target=_read_serial, args=(port, baudrate, threshold), daemon=True)
    _thread.start()

def stop():
    _stop_event.set()
    if _thread:
        _thread.join()

def get_samples_df():
    """Return a DataFrame of buffered samples."""
    if not SAMPLE_BUFFER:
        return pd.DataFrame()
    return pd.DataFrame(list(SAMPLE_BUFFER))
