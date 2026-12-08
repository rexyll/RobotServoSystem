#!/usr/bin/env python3
"""Best-effort, read-only Linux process/system/cgroup resource observations."""
from __future__ import annotations

import os
from pathlib import Path


PROC_STATUS_KEYS = {
    "VmRSS": "vm_rss_kb",
    "VmHWM": "vm_hwm_kb",
    "RssAnon": "rss_anon_kb",
    "RssFile": "rss_file_kb",
    "RssShmem": "rss_shmem_kb",
    "VmSwap": "vm_swap_kb",
}
PROC_IO_KEYS = {
    "rchar": "rchar_bytes",
    "wchar": "wchar_bytes",
    "syscr": "read_syscalls",
    "syscw": "write_syscalls",
    "read_bytes": "read_bytes",
    "write_bytes": "write_bytes",
    "cancelled_write_bytes": "cancelled_write_bytes",
}


def parse_proc_status(text):
    """Parse selected numeric fields from /proc/<pid>/status."""
    found = {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        key, raw = line.split(":", 1)
        if key not in PROC_STATUS_KEYS:
            continue
        token = raw.strip().split()
        try:
            found[PROC_STATUS_KEYS[key]] = int(token[0]) if token else None
        except ValueError:
            found[PROC_STATUS_KEYS[key]] = None
    return {mapped: found.get(mapped) for mapped in PROC_STATUS_KEYS.values()}


def parse_proc_io(text):
    """Parse documented numeric counters from /proc/<pid>/io."""
    values = {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        key, raw = line.split(":", 1)
        if key not in PROC_IO_KEYS:
            continue
        try:
            values[PROC_IO_KEYS[key]] = int(raw.strip())
        except ValueError:
            values[PROC_IO_KEYS[key]] = None
    return {mapped: values.get(mapped) for mapped in PROC_IO_KEYS.values()}


def parse_psi(text):
    """Parse PSI some/full average windows and cumulative microseconds."""
    result = {}
    for line in text.splitlines():
        tokens = line.split()
        if not tokens or tokens[0] not in ("some", "full"):
            continue
        row = {}
        for token in tokens[1:]:
            if "=" not in token:
                continue
            key, raw = token.split("=", 1)
            try:
                row[key] = float(raw) if key.startswith("avg") else int(raw)
            except ValueError:
                row[key] = None
        result[tokens[0]] = row
    return result


def parse_flat_key_value(text):
    """Parse cgroup flat key/value files without relying on line order."""
    result = {}
    for line in text.splitlines():
        tokens = line.split()
        if len(tokens) >= 2:
            try:
                result[tokens[0]] = int(tokens[1])
            except ValueError:
                continue
    return result


def parse_io_stat(text):
    """Parse cgroup v2 io.stat keyed by major:minor device identity."""
    result = {}
    for line in text.splitlines():
        tokens = line.split()
        if not tokens:
            continue
        values = {}
        for token in tokens[1:]:
            if "=" not in token:
                continue
            key, raw = token.split("=", 1)
            try:
                values[key] = int(raw)
            except ValueError:
                values[key] = None
        result[tokens[0]] = values
    return result


def _read_text(path):
    try:
        return Path(path).read_text(encoding="ascii")
    except (OSError, UnicodeError):
        return None


def _cgroup_v2_directory():
    membership = _read_text("/proc/self/cgroup")
    if membership is None:
        return None, None
    relative = None
    for line in membership.splitlines():
        fields = line.split(":", 2)
        if len(fields) == 3 and fields[0] == "0" and fields[1] == "":
            relative = fields[2]
            break
    if relative is None:
        return None, None
    root = Path("/sys/fs/cgroup")
    try:
        root_resolved = root.resolve()
        candidate = (root / relative.lstrip("/")).resolve()
        if os.path.commonpath((str(root_resolved), str(candidate))) != str(root_resolved):
            return relative, None
        if not candidate.is_dir():
            return relative, None
        return relative, candidate
    except (OSError, ValueError):
        return relative, None


def _read_int(path):
    raw = _read_text(path)
    if raw is None:
        return None
    try:
        return int(raw.strip())
    except ValueError:
        return None


def collect_resource_snapshot():
    """Collect optional counters; does not write sysfs, procfs, or cgroup controls."""
    status_text = _read_text("/proc/self/status")
    io_text = _read_text("/proc/self/io")
    process = {
        "status": parse_proc_status(status_text) if status_text is not None else None,
        "io": parse_proc_io(io_text) if io_text is not None else None,
    }

    system_psi = {}
    for resource in ("cpu", "memory", "io"):
        raw = _read_text("/proc/pressure/" + resource)
        system_psi[resource] = parse_psi(raw) if raw is not None else None

    relative, directory = _cgroup_v2_directory()
    cgroup = None
    if relative is not None:
        if directory is None:
            cgroup = {"version": 2, "relative_path": relative, "available": False}
        else:
            cpu_raw = _read_text(directory / "cpu.stat")
            cpu_local_raw = _read_text(directory / "cpu.stat.local")
            events_raw = _read_text(directory / "memory.events")
            memory_stat_raw = _read_text(directory / "memory.stat")
            io_stat_raw = _read_text(directory / "io.stat")
            cgroup = {
                "version": 2,
                "relative_path": relative,
                "available": True,
                "cpu_max": (_read_text(directory / "cpu.max") or "").strip() or None,
                "cpuset_cpus_effective": (_read_text(directory / "cpuset.cpus.effective") or "").strip() or None,
                "cpuset_mems_effective": (_read_text(directory / "cpuset.mems.effective") or "").strip() or None,
                "memory_max": (_read_text(directory / "memory.max") or "").strip() or None,
                "memory_high": (_read_text(directory / "memory.high") or "").strip() or None,
                "pids_current": _read_int(directory / "pids.current"),
                "pids_max": (_read_text(directory / "pids.max") or "").strip() or None,
                "cpu_stat": parse_flat_key_value(cpu_raw) if cpu_raw is not None else None,
                "cpu_stat_local": parse_flat_key_value(cpu_local_raw) if cpu_local_raw is not None else None,
                "memory_current_bytes": _read_int(directory / "memory.current"),
                "memory_peak_bytes": _read_int(directory / "memory.peak"),
                "memory_events": parse_flat_key_value(events_raw) if events_raw is not None else None,
                "memory_stat": parse_flat_key_value(memory_stat_raw) if memory_stat_raw is not None else None,
                "io_stat": parse_io_stat(io_stat_raw) if io_stat_raw is not None else None,
                "pressure": {
                    resource: parse_psi(raw) if raw is not None else None
                    for resource in ("cpu", "memory", "io")
                    for raw in [_read_text(directory / (resource + ".pressure"))]
                },
            }

    return {
        "source": "best_effort_read_only_procfs_cgroup_v2",
        "process": process,
        "system_psi": system_psi,
        "cgroup_v2": cgroup,
    }
