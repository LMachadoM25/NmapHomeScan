---
name: network-scan
description: Scans the local network and returns active hosts with open ports
---

# Network Scan

Use this skill when the user asks about:
- Which devices are connected to the network
- Whether a new host appeared on the network
- Current network status or active hosts
- Running a network scan on demand

## How to use

When triggered, use the `exec` tool to run the scan script:

```bash
/opt/netscan/venv/bin/python3 /opt/netscan/scan.py
```

## Response format

After running the scan, present the results in natural language:
- List active hosts with their IPs
- Mention any open ports found and what services they likely represent
- Flag anything that looks unusual (unexpected open ports, unknown devices)
- If the baseline was just created, explain what that means

## Notes

- The script compares against a saved baseline (`/opt/netscan/baseline.json`)
- New hosts trigger a port scan automatically
- If the script output is empty, the network state matches the baseline (no changes)
- Reassure the user if everything looks normal; flag clearly if something needs attention
