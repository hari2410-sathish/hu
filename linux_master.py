#!/usr/bin/env python3
"""Linux Master: a dependency-free Linux administration dashboard."""

from __future__ import annotations

import argparse
import datetime as dt
import os
import platform
import shutil
import socket
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence


@dataclass(frozen=True)
class CommandResult:
    command: Sequence[str]
    returncode: int
    stdout: str
    stderr: str


def run_command(command: Sequence[str], timeout: int = 8) -> CommandResult:
    """Run a command safely and return captured text output."""
    if not command or shutil.which(command[0]) is None:
        return CommandResult(command, 127, "", f"command not found: {command[0] if command else ''}")
    try:
        completed = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return CommandResult(command, completed.returncode, completed.stdout.strip(), completed.stderr.strip())
    except subprocess.TimeoutExpired:
        return CommandResult(command, 124, "", f"timed out after {timeout}s")


def section(title: str) -> None:
    print(f"\n{'=' * 8} {title} {'=' * 8}")


def print_kv(rows: Iterable[tuple[str, str]]) -> None:
    rows = list(rows)
    width = max((len(key) for key, _ in rows), default=0)
    for key, value in rows:
        print(f"{key:<{width}} : {value}")


def bytes_to_human(value: int) -> str:
    size = float(value)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if size < 1024 or unit == "TiB":
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{value} B"


def read_meminfo() -> dict[str, int]:
    meminfo: dict[str, int] = {}
    path = Path("/proc/meminfo")
    if not path.exists():
        return meminfo
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        key, _, rest = line.partition(":")
        parts = rest.strip().split()
        if parts and parts[0].isdigit():
            meminfo[key] = int(parts[0]) * 1024
    return meminfo


def read_uptime() -> str:
    try:
        uptime_seconds = float(Path("/proc/uptime").read_text(encoding="utf-8").split()[0])
    except (FileNotFoundError, IndexError, ValueError):
        return "unknown"
    delta = dt.timedelta(seconds=int(uptime_seconds))
    return str(delta)


def system_summary() -> None:
    meminfo = read_meminfo()
    total = meminfo.get("MemTotal", 0)
    available = meminfo.get("MemAvailable", 0)
    used = max(total - available, 0) if total else 0
    disk = shutil.disk_usage("/")
    load = os.getloadavg() if hasattr(os, "getloadavg") else (0.0, 0.0, 0.0)

    section("System")
    print_kv(
        (
            ("Hostname", socket.gethostname()),
            ("Platform", platform.platform()),
            ("Kernel", platform.release()),
            ("Architecture", platform.machine()),
            ("Python", platform.python_version()),
            ("Uptime", read_uptime()),
            ("Load average", ", ".join(f"{item:.2f}" for item in load)),
            ("CPU cores", str(os.cpu_count() or "unknown")),
            ("Memory", f"{bytes_to_human(used)} used / {bytes_to_human(total)} total"),
            ("Root disk", f"{bytes_to_human(disk.used)} used / {bytes_to_human(disk.total)} total"),
        )
    )


def process_view(sort: str, limit: int) -> None:
    order = "-%cpu" if sort == "cpu" else "-%mem"
    result = run_command(["ps", "axo", "pid,user,%cpu,%mem,comm", f"--sort={order}"], timeout=8)
    section(f"Top processes by {sort}")
    if result.returncode != 0:
        print(result.stderr or "unable to read process list")
        return
    lines = result.stdout.splitlines()
    for line in lines[: max(limit + 1, 1)]:
        print(line)


def network_summary() -> None:
    section("Network interfaces")
    for command in (["ip", "-brief", "addr"], ["ip", "route"], ["ss", "-tulpen"]):
        result = run_command(command, timeout=8)
        print(f"\n$ {' '.join(command)}")
        if result.returncode == 0 and result.stdout:
            print(result.stdout)
        else:
            print(result.stderr or "no output")


def services_status(names: Sequence[str]) -> None:
    section("Services")
    if not names:
        names = ("ssh", "cron", "NetworkManager")
    for name in names:
        result = run_command(["systemctl", "is-active", name], timeout=5)
        state = result.stdout or result.stderr or "unknown"
        print(f"{name}: {state}")


def logs(lines: int) -> None:
    section("Recent logs")
    result = run_command(["journalctl", "-n", str(lines), "--no-pager"], timeout=10)
    if result.returncode == 0 and result.stdout:
        print(result.stdout)
        return
    syslog = Path("/var/log/syslog")
    if syslog.exists():
        print("\n".join(syslog.read_text(encoding="utf-8", errors="replace").splitlines()[-lines:]))
        return
    print(result.stderr or "no readable logs found")


def command_runner(command: str, execute: bool) -> int:
    section("Command runner")
    print(f"Command: {command}")
    if not execute:
        print("Dry run only. Add --execute to run this command.")
        return 0
    completed = subprocess.run(command, shell=True, check=False)  # noqa: S602 - explicit user command runner.
    return completed.returncode


def dashboard() -> None:
    system_summary()
    process_view("cpu", 8)
    network_summary()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Linux Master administration dashboard")
    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser("summary", help="show system summary")

    processes = subparsers.add_parser("processes", help="show top processes")
    processes.add_argument("--sort", choices=("cpu", "memory"), default="cpu")
    processes.add_argument("--limit", type=int, default=15)

    subparsers.add_parser("network", help="show network summary")

    services = subparsers.add_parser("services", help="check service status")
    services.add_argument("names", nargs="*")

    log_parser = subparsers.add_parser("logs", help="show recent logs")
    log_parser.add_argument("--lines", type=int, default=40)

    runner = subparsers.add_parser("run", help="dry-run or execute a shell command")
    runner.add_argument("shell_command")
    runner.add_argument("--execute", action="store_true")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        dashboard()
    elif args.command == "summary":
        system_summary()
    elif args.command == "processes":
        process_view(args.sort, max(args.limit, 1))
    elif args.command == "network":
        network_summary()
    elif args.command == "services":
        services_status(args.names)
    elif args.command == "logs":
        logs(max(args.lines, 1))
    elif args.command == "run":
        return command_runner(args.shell_command, args.execute)
    else:
        parser.error(f"unknown command: {args.command}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
