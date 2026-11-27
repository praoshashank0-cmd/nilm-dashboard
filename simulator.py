import threading
import time
import random
import collections
from datetime import datetime

# Reuse the same buffer defined in serial_reader (import path)
from serial_reader import SAMPLE_BUFFER, _stop_event

_sim_thread = None

def _generate_data(threshold=2.0):
    while not _stop_event.is_set():
        # Simulate realistic ranges
        voltage = round(random.uniform(210, 250), 2)
        current = round(random.uniform(0, 5), 2)
        power = round(voltage * current * random.uniform(0.9, 1.1), 2)
        pf = round(random.uniform(0.8, 1.0), 2)
        freq = round(random.uniform(49.5, 50.5), 2)
        energy = round(random.uniform(0, 10), 2)
        load = "No load" if power < threshold else "Load"
        SAMPLE_BUFFER.append({
            "timestamp": datetime.now(),
            "voltage": voltage,
            "current": current,
            "power": power,
            "pf": pf,
            "freq": freq,
            "energy": energy,
            "load": load,
            "source": "SIMULATED",
        })
        time.sleep(1)

def start_simulation(threshold=2.0):
    global _sim_thread
    if _sim_thread and _sim_thread.is_alive():
        return
    _stop_event.clear()
    _sim_thread = threading.Thread(target=_generate_data, args=(threshold,), daemon=True)
    _sim_thread.start()

def stop_simulation():
    _stop_event.set()
    if _sim_thread:
        _sim_thread.join()
