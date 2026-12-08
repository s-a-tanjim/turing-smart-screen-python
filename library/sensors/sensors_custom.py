# SPDX-License-Identifier: GPL-3.0-or-later
#
# turing-smart-screen-python - a Python system monitor and library for USB-C displays like Turing Smart Screen or XuanFang
# https://github.com/mathoudebine/turing-smart-screen-python/
#
# Copyright (C) 2021 Matthieu Houdebine (mathoudebine)
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

# This file allows to add custom data source as sensors and display them in System Monitor themes
# There is no limitation on how much custom data source classes can be added to this file
# See CustomDataExample theme for the theme implementation part

import math
import platform
from abc import ABC, abstractmethod
from typing import List


# Custom data classes must be implemented in this file, inherit the CustomDataSource and implement its 2 methods
class CustomDataSource(ABC):
    @abstractmethod
    def as_numeric(self) -> float:
        # Numeric value will be used for graph and radial progress bars
        # If there is no numeric value, keep this function empty
        pass

    @abstractmethod
    def as_string(self) -> str:
        # Text value will be used for text display and radial progress bar inner text
        # Numeric value can be formatted here to be displayed as expected
        # It is also possible to return a text unrelated to the numeric value
        # If this function is empty, the numeric value will be used as string without formatting
        pass

    @abstractmethod
    def last_values(self) -> List[float]:
        # List of last numeric values will be used for plot graph
        # If you do not want to draw a line graph or if your custom data has no numeric values, keep this function empty
        pass


# Example for a custom data class that has numeric and text values
class ExampleCustomNumericData(CustomDataSource):
    # This list is used to store the last 10 values to display a line graph
    last_val = [math.nan] * 10  # By default, it is filed with math.nan values to indicate there is no data stored

    def as_numeric(self) -> float:
        # Numeric value will be used for graph and radial progress bars
        # Here a Python function from another module can be called to get data
        # Example: self.value = my_module.get_rgb_led_brightness() / audio.system_volume() ...
        self.value = 75.845

        # Store the value to the history list that will be used for line graph
        self.last_val.append(self.value)
        # Also remove the oldest value from history list
        self.last_val.pop(0)

        return self.value

    def as_string(self) -> str:
        # Text value will be used for text display and radial progress bar inner text.
        # Numeric value can be formatted here to be displayed as expected
        # It is also possible to return a text unrelated to the numeric value
        # If this function is empty, the numeric value will be used as string without formatting
        # Example here: format numeric value: add unit as a suffix, and keep 1 digit decimal precision
        return f'{self.value:>5.1f}%'
        # Important note! If your numeric value can vary in size, be sure to display it with a default size.
        # E.g. if your value can range from 0 to 9999, you need to display it with at least 4 characters every time.
        # --> return f'{self.as_numeric():>4}%'
        # Otherwise, part of the previous value can stay displayed ("ghosting") after a refresh

    def last_values(self) -> List[float]:
        # List of last numeric values will be used for plot graph
        return self.last_val


# Example for a custom data class that only has text values
class ExampleCustomTextOnlyData(CustomDataSource):
    def as_numeric(self) -> float:
        # If there is no numeric value, keep this function empty
        pass

    def as_string(self) -> str:
        # If a custom data class only has text values, it won't be possible to display graph or radial bars
        return "Python: " + platform.python_version()

    def last_values(self) -> List[float]:
        # If a custom data class only has text values, it won't be possible to display line graph
        pass


# Custom data used by the CatNap theme: values the standard sensors do not offer in these formats
# (memory and disk in GB, compact uptime, fan speed in RPM, SSD temperature, network speed in Mbps)
class _SystemProbe:
    # Shared helpers: psutil is imported on first use so this file can still be loaded without it
    @staticmethod
    def psutil():
        import psutil
        return psutil

    @staticmethod
    def lhm():
        # LibreHardwareMonitor module, on Windows, once the program has loaded it for the other sensors
        # (HW_SENSORS: AUTO or LHM). None elsewhere: never load it a second time here
        import sys
        return sys.modules.get("library.sensors.sensors_librehardwaremonitor")

    @staticmethod
    def lhm_values(hardware_types: tuple, sensor_type: str) -> List[float]:
        # Values of every LibreHardwareMonitor sensor of this type (e.g. "Fan") on hardware of these types
        lhm = _SystemProbe.lhm()
        if lhm is None:
            return []
        kinds, types = lhm.Hardware.HardwareType, lhm.Hardware.SensorType
        wanted = [getattr(kinds, name) for name in hardware_types if hasattr(kinds, name)]
        # GPUs are refreshed every few seconds by the standard GPU sensor: only read them, from another thread
        refreshed_elsewhere = [getattr(kinds, name) for name in ("GpuNvidia", "GpuAmd", "GpuIntel") if hasattr(kinds, name)]
        values = []
        for hardware in lhm.handle.Hardware:
            if not any(hardware.HardwareType == kind for kind in wanted):
                continue
            for part in [hardware, *hardware.SubHardware]:  # motherboard fans are in its Super I/O sub-hardware
                if not any(hardware.HardwareType == kind for kind in refreshed_elsewhere):
                    part.Update()
                values += [float(sensor.Value) for sensor in part.Sensors
                           if sensor.SensorType == getattr(types, sensor_type) and sensor.Value is not None]
        return values

    @staticmethod
    def fan_speeds() -> List[float]:
        # Speed of every fan, in RPM
        import sys
        if sys.platform != "win32":
            return [fan.current for entries in _SystemProbe.psutil().sensors_fans().values() for fan in entries]

        # On Windows psutil does not see fans: use LibreHardwareMonitor. Motherboard fans need the PawnIO driver
        return _SystemProbe.lhm_values(("Motherboard", "EmbeddedController", "Cooler", "GpuNvidia", "GpuAmd", "GpuIntel"), "Fan")

    @staticmethod
    def gigabytes(size: float) -> str:
        value = size / 1024 ** 3
        return f'{value:.1f}' if value < 100 else f'{value:.0f}'


class RamUsage(CustomDataSource):
    # Used / total memory, e.g. "14.3 / 61 GB"
    def as_numeric(self) -> float:
        pass

    def as_string(self) -> str:
        memory = _SystemProbe.psutil().virtual_memory()
        used = memory.total - memory.available
        return f'{_SystemProbe.gigabytes(used)} / {memory.total / 1024 ** 3:.0f} GB'

    def last_values(self) -> List[float]:
        pass


class DiskUsage(CustomDataSource):
    # Used / usable space of the system disk in decimal GB like the standard disk sensor, e.g. "385 / 476 GB"
    def as_numeric(self) -> float:
        pass

    def as_string(self) -> str:
        disk = _SystemProbe.psutil().disk_usage("/")
        return f'{disk.used / 10 ** 9:.0f} / {(disk.used + disk.free) / 10 ** 9:.0f} GB'

    def last_values(self) -> List[float]:
        pass


class UptimeShort(CustomDataSource):
    # Time since boot, e.g. "12d 4h 32m"
    def as_numeric(self) -> float:
        pass

    def as_string(self) -> str:
        import time
        minutes = int(time.time() - _SystemProbe.psutil().boot_time()) // 60
        days, hours, minutes = minutes // 1440, minutes % 1440 // 60, minutes % 60
        if days:
            return f'{days}d {hours}h {minutes}m'
        return f'{hours}h {minutes}m'

    def last_values(self) -> List[float]:
        pass


class FanRpm(CustomDataSource):
    # Fastest fan reported by the system, e.g. "992 RPM", or "Idle" when every fan is stopped (laptops stop them
    # when cool). "--" if the system reports no fan
    def as_numeric(self) -> float:
        pass

    def as_string(self) -> str:
        try:
            speeds = _SystemProbe.fan_speeds()
            if max(speeds) == 0:
                return 'Idle'
            return f'{int(max(speeds))} RPM'
        except Exception:
            return '--'

    def last_values(self) -> List[float]:
        pass


class SsdTemperature(CustomDataSource):
    # Temperature of the first NVMe drive, e.g. "30°C". "--" if the system does not report it
    def as_numeric(self) -> float:
        pass

    def as_string(self) -> str:
        import sys
        try:
            if sys.platform == "win32":
                # psutil has no temperatures on Windows: first drive that reports one, through LibreHardwareMonitor
                return f'{int(_SystemProbe.lhm_values(("Storage",), "Temperature")[0])}°C'
            return f'{int(_SystemProbe.psutil().sensors_temperatures()["nvme"][0].current)}°C'
        except Exception:
            return '--'

    def last_values(self) -> List[float]:
        pass


class _NetSpeed(CustomDataSource):
    # Speed in bits per second, added up over the ETH and WLO interfaces set in config.yaml
    HISTORY_SIZE = 39
    counter = ""  # psutil counter to follow: bytes_sent or bytes_recv

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        # Each direction keeps its own history and its own last reading
        cls.history = [math.nan] * cls.HISTORY_SIZE
        cls.previous = None  # (time, bytes) of the previous reading
        cls.speed = 0.0

    def as_numeric(self) -> float:
        import time
        import library.config as config
        cls = type(self)
        cards = [config.CONFIG_DATA["config"].get(key, "") for key in ("ETH", "WLO")]
        counters = _SystemProbe.psutil().net_io_counters(pernic=True)
        total = sum(getattr(counters[card], cls.counter) for card in cards if card in counters)
        now = time.monotonic()
        if cls.previous is not None and now > cls.previous[0]:
            cls.speed = max(0.0, (total - cls.previous[1]) * 8 / (now - cls.previous[0]))
        cls.previous = (now, total)

        cls.history.append(cls.speed)
        cls.history.pop(0)
        return cls.speed

    def as_string(self) -> str:
        speed = type(self).speed
        if speed >= 99_950_000:
            return f'{speed / 1_000_000:.0f} Mbps'
        if speed >= 1_000_000:
            return f'{speed / 1_000_000:.1f} Mbps'
        return f'{speed / 1000:.0f} Kbps'

    def last_values(self) -> List[float]:
        return type(self).history


class NetUpload(_NetSpeed):
    counter = "bytes_sent"


class NetDownload(_NetSpeed):
    counter = "bytes_recv"


class NetLatency(CustomDataSource):
    # Round-trip time of one ping to the PING address set in config.yaml, e.g. "12 ms".
    # "--" when there is no answer within a second, or when the system does not allow sending pings
    TIMEOUT = 1  # in seconds: this reading holds up the other custom values while it waits

    def as_numeric(self) -> float:
        pass

    def as_string(self) -> str:
        try:
            from ping3 import ping
            import library.config as config
            address = config.CONFIG_DATA["config"].get("PING", "127.0.0.1")
            delay = ping(dest_addr=address, unit="ms", timeout=self.TIMEOUT)
        except Exception:
            return '--'
        if not delay:  # None on timeout, False when the address cannot be resolved
            return '--'
        if delay < 1:
            return '<1 ms'
        return f'{delay:.0f} ms'

    def last_values(self) -> List[float]:
        pass


class _GpuLoads:
    # Load of every GPU, for laptops with two of them: the standard GPU sensor only reads the Nvidia (or AMD) card,
    # which stays at 0 % while the integrated GPU does the everyday work.
    # The integrated GPU load is the busy time of its engines, read from the kernel's per-process DRM statistics
    # (/proc/<pid>/fdinfo, the same source as htop's GPU meter). Linux only: elsewhere it is reported as missing.
    INTEGRATED_NAMES = {"i915": "Intel", "amdgpu": "AMD"}

    previous = None  # (time, {client: engine busy time in ns}) of the previous reading
    integrated = math.nan  # in %
    integrated_name = "iGPU"
    dedicated = math.nan  # in %
    dedicated_name = None

    @classmethod
    def _engine_times(cls) -> dict:
        import os
        clients = {}
        for pid in filter(str.isdigit, os.listdir("/proc")):
            fd_dir = f"/proc/{pid}/fd"
            try:
                fds = os.listdir(fd_dir)
            except OSError:
                continue  # process gone, or owned by another user
            for fd in fds:
                try:
                    if not os.readlink(f"{fd_dir}/{fd}").startswith("/dev/dri/"):
                        continue
                    with open(f"/proc/{pid}/fdinfo/{fd}") as file:
                        info = dict(line.rstrip("\n").split(":\t", 1) for line in file if ":\t" in line)
                except (OSError, ValueError):
                    continue
                driver = info.get("drm-driver")
                if driver not in cls.INTEGRATED_NAMES:
                    continue
                cls.integrated_name = cls.INTEGRATED_NAMES[driver]
                # A client can be reached through several file descriptors: count it once
                clients[(info.get("drm-pdev"), info.get("drm-client-id"))] = sum(
                    int(value.split()[0]) for key, value in info.items()
                    if key.startswith("drm-engine-") and not key.startswith("drm-engine-capacity-"))
        return clients

    @classmethod
    def refresh(cls):
        import time
        try:
            now, clients = time.monotonic(), cls._engine_times()
            if cls.previous is not None and clients and now > cls.previous[0]:
                busy = sum(max(0, value - cls.previous[1][client]) for client, value in clients.items()
                           if client in cls.previous[1])
                cls.integrated = min(100.0, busy / ((now - cls.previous[0]) * 1e9) * 100)
            elif not clients:
                cls.integrated = math.nan
            cls.previous = (now, clients)
        except Exception:
            cls.integrated = math.nan

        try:
            # Reuse the value the standard GPU sensor has just read, instead of querying the card a second time
            import library.stats as stats
            cls.dedicated = stats.Gpu.last_values_gpu_percentage[-1]
        except Exception:
            cls.dedicated = math.nan

        if cls.dedicated_name is None and not math.isnan(cls.dedicated):
            cls.dedicated_name = "GPU"
            try:
                import GPUtil
                name = GPUtil.getGPUs()[0].name
                cls.dedicated_name = next((word for word in ("RTX", "GTX") if word in name), "Nvidia")
            except Exception:
                pass

    @classmethod
    def available(cls) -> list:  # [(name, load in %)] of the GPUs that report a load
        loads = [(cls.integrated_name, cls.integrated), (cls.dedicated_name, cls.dedicated)]
        return [(name, load) for name, load in loads if not math.isnan(load)]


class GpuBusiest(CustomDataSource):
    # Load of the busiest GPU, e.g. "41%"
    HISTORY_SIZE = 55
    history = [math.nan] * HISTORY_SIZE
    value = math.nan

    def as_numeric(self) -> float:
        cls = type(self)
        _GpuLoads.refresh()
        loads = [load for _, load in _GpuLoads.available()]
        cls.value = max(loads) if loads else math.nan
        cls.history.append(cls.value)
        cls.history.pop(0)
        return cls.value

    def as_string(self) -> str:
        value = type(self).value
        return '--' if math.isnan(value) else f'{value:.0f}%'

    def last_values(self) -> List[float]:
        return type(self).history


class GpuBreakdown(CustomDataSource):
    # Load of each GPU, e.g. "Intel 41%  RTX 0%". Shows the readings taken by GpuBusiest: list that one first
    def as_numeric(self) -> float:
        pass

    def as_string(self) -> str:
        loads = _GpuLoads.available()
        return '  '.join(f'{name} {load:.0f}%' for name, load in loads) if loads else '--'

    def last_values(self) -> List[float]:
        pass


class GpuTemperature(CustomDataSource):
    # Temperature of the GPU read by the standard GPU sensor, e.g. "45°C", or "--" while it reports none.
    # The standard TEMPERATURE text hides itself for good after its first missing reading, which happens all the time
    # on laptops: the dedicated GPU is powered off when idle. This one comes back as soon as the GPU reports again
    def as_numeric(self) -> float:
        pass

    def as_string(self) -> str:
        try:
            import library.stats as stats
            value = stats.Gpu.last_values_gpu_temperature[-1]
            return '--' if math.isnan(value) else f'{int(value)}°C'
        except Exception:
            return '--'

    def last_values(self) -> List[float]:
        pass