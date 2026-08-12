#!/usr/bin/env python3
"""
homelab-netscan — Network scanner with Telegram alerts
Scans the local subnet with nmap, compares against a saved baseline,
and sends Telegram notifications when hosts appear or disappear.
"""

import subprocess
import json
import os
import datetime
import requests

# ─── Configuration ───────────────────────────────────────────────────────────

SUBNET        = "192.168.1.0/24"   # Change to your subnet
BASELINE_FILE = "/opt/netscan/baseline.json"
BOT_TOKEN     = "YOUR_BOT_TOKEN"   # From @BotFather on Telegram
CHAT_ID       = "YOUR_CHAT_ID"     # Your Telegram chat ID

# ─── Functions ────────────────────────────────────────────────────────────────

def run_scan(subnet: str) -> set:
    """Discover active hosts on the subnet using nmap ping scan."""
    result = subprocess.run(
        ["nmap", "-sn", "-oG", "-", subnet],
        capture_output=True,
        text=True
    )
    hosts = set()
    for line in result.stdout.splitlines():
        if "Host:" in line and "Status: Up" in line:
            ip = line.split()[1]
            hosts.add(ip)
    return hosts


def scan_ports(ip: str) -> list:
    """Run a fast port scan on a specific host."""
    result = subprocess.run(
        ["nmap", "-F", ip, "-oG", "-"],
        capture_output=True,
        text=True
    )
    ports = []
    for line in result.stdout.splitlines():
        if "Ports:" in line:
            ports.append(line.strip())
    return ports


def send_telegram(message: str) -> None:
    """Send a message to Telegram via the bot."""
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": message,
        "parse_mode": "Markdown"
    }
    try:
        requests.post(url, json=payload, timeout=10)
    except requests.RequestException as e:
        print(f"[ERROR] Failed to send Telegram message: {e}")


def load_baseline() -> set | None:
    """Load the saved baseline from disk. Returns None if it doesn't exist."""
    if not os.path.exists(BASELINE_FILE):
        return None
    with open(BASELINE_FILE) as f:
        return set(json.load(f))


def save_baseline(hosts: set) -> None:
    """Save the current host list as the new baseline."""
    os.makedirs(os.path.dirname(BASELINE_FILE), exist_ok=True)
    with open(BASELINE_FILE, "w") as f:
        json.dump(sorted(hosts), f, indent=2)


# ─── Main logic ───────────────────────────────────────────────────────────────

def main():
    timestamp = datetime.datetime.now().strftime("%d/%m %H:%M")
    current   = run_scan(SUBNET)

    # First run: create baseline and notify
    baseline = load_baseline()
    if baseline is None:
        save_baseline(current)
        send_telegram(
            f"✅ *Baseline criado* — {timestamp}\n"
            f"{len(current)} hosts detectados:\n"
            + "\n".join(f"• `{ip}`" for ip in sorted(current))
        )
        return

    # Compare current scan against baseline
    new_hosts  = current - baseline
    gone_hosts = baseline - current
    alerts     = []

    if new_hosts:
        for ip in sorted(new_hosts):
            ports = scan_ports(ip)
            port_info = "\n".join(ports) if ports else "_Nenhuma porta identificada_"
            alerts.append(
                f"🆕 *Novo host detectado:* `{ip}`\n{port_info}"
            )
        # Update baseline to include new hosts
        save_baseline(current)

    if gone_hosts:
        gone_list = ", ".join(f"`{ip}`" for ip in sorted(gone_hosts))
        alerts.append(f"⚠️ *Hosts desconectados:* {gone_list}")

    if alerts:
        header  = f"🔍 *Scan {timestamp}*\n\n"
        message = header + "\n\n".join(alerts)
        send_telegram(message)


if __name__ == "__main__":
    main()
