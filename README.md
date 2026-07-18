# Linux Master

Linux Master is a lightweight, dependency-free terminal application for Linux systems.
It gives you a practical dashboard for common administration checks without requiring
root access for read-only views.

## Features

- System summary: host, kernel, uptime, CPU, memory, disk, and load average
- Process viewer: top processes by CPU or memory
- Network summary: interfaces, addresses, routes, and listening ports
- Service status checks through `systemctl` when available
- Log viewer for recent `journalctl` entries with a fallback to `/var/log/syslog`
- Safety-first command runner with dry-run mode by default

## Requirements

- Linux
- Python 3.9+
- Standard Linux command-line tools such as `ps`, `df`, `ip`, and optionally
  `systemctl` / `journalctl`

No third-party Python packages are required.

## Usage

Run the dashboard:

```bash
python3 linux_master.py
```

Show a one-shot system summary:

```bash
python3 linux_master.py summary
```

List top processes:

```bash
python3 linux_master.py processes --sort memory --limit 10
```

Inspect network state:

```bash
python3 linux_master.py network
```

Check services:

```bash
python3 linux_master.py services ssh cron
```

View recent logs:

```bash
python3 linux_master.py logs --lines 50
```

Preview a shell command without executing it:

```bash
python3 linux_master.py run "sudo apt update"
```

Execute a command intentionally:

```bash
python3 linux_master.py run --execute "whoami"
```

## Safety notes

`linux_master.py run` uses dry-run mode unless `--execute` is provided. The app does
not hide permission errors; if a command needs elevated privileges, run the app or the
specific command with the privileges you trust.
