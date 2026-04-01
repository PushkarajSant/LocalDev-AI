"""Collect host system info and write host_info.json (cross-platform Python)."""
import json
import os
import platform
import shutil
import subprocess
import datetime

def get_version(cmd):
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
        out = (result.stdout or result.stderr or "").strip().split("\n")[0]
        return out if out else None
    except Exception:
        return None

# Memory via wmic on Windows
total_mb = 0
avail_mb = 0
try:
    out = subprocess.check_output(
        ["wmic", "OS", "get", "TotalVisibleMemorySize,FreePhysicalMemory", "/value"],
        text=True, timeout=10
    )
    for line in out.strip().splitlines():
        if line.startswith("TotalVisibleMemorySize="):
            total_mb = int(line.split("=")[1]) // 1024
        elif line.startswith("FreePhysicalMemory="):
            avail_mb = int(line.split("=")[1]) // 1024
except Exception:
    pass

# CPU name via wmic
cpu_name = platform.processor()
try:
    out = subprocess.check_output(
        ["wmic", "cpu", "get", "Name", "/value"],
        text=True, timeout=10
    )
    for line in out.strip().splitlines():
        if line.startswith("Name="):
            cpu_name = line.split("=", 1)[1].strip()
except Exception:
    pass

# OS caption via wmic
os_name = f"{platform.system()} {platform.release()}"
try:
    out = subprocess.check_output(
        ["wmic", "os", "get", "Caption", "/value"],
        text=True, timeout=10
    )
    for line in out.strip().splitlines():
        if line.startswith("Caption="):
            os_name = line.split("=", 1)[1].strip()
except Exception:
    pass

# Disk
drive = os.path.splitdrive(os.path.abspath(__file__))[0] or "C:"
try:
    usage = shutil.disk_usage(drive + "\\")
    disk = {
        "drive": drive,
        "total_gb": round(usage.total / (1024**3), 1),
        "used_gb": round(usage.used / (1024**3), 1),
        "free_gb": round(usage.free / (1024**3), 1),
    }
except Exception:
    disk = {"drive": drive, "total_gb": 0, "used_gb": 0, "free_gb": 0}

info = {
    "hostname": platform.node(),
    "os": {
        "name": os_name,
        "version": platform.version(),
        "build": platform.version().split(".")[-1],
        "arch": platform.machine(),
    },
    "cpu": {
        "name": cpu_name,
        "cores": os.cpu_count(),
        "logical_processors": str(os.cpu_count()),
    },
    "memory": {
        "total_mb": total_mb,
        "available_mb": avail_mb,
    },
    "disk": disk,
    "runtimes": {
        "Python": get_version(["python", "--version"]),
        "Node.js": get_version(["node", "--version"]),
        "Java": get_version(["java", "-version"]),
        "Go": get_version(["go", "version"]),
        "Docker": get_version(["docker", "--version"]),
    },
    "collected_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
}

out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "agent", "host_info.json")
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(info, f, indent=2)

print(f"Host info written to: {out_path}")
print(json.dumps(info, indent=2))
