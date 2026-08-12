# homelab-netscan

Automatic network scanner using nmap + OpenClaw + Telegram.

Every 30 minutes a Python script scans your local subnet, compares the results against a saved baseline, and sends a Telegram alert when a new host appears or a known device disconnects. You can also query the agent directly via Telegram chat.

```
cron (30min)
    └── scan.py
            ├── nmap discovers hosts
            ├── compares with baseline.json
            └── Telegram alert (only on changes)

Telegram chat → OpenClaw agent → scan.py → natural language response
```

---

## Requirements

- Notebook or PC running Ubuntu / Debian
- [Telegram](https://telegram.org) account
- [OpenRouter](https://openrouter.ai) account (free tier)
- [Tailscale](https://tailscale.com) account (free for personal use)

---

## Phase 1 — Prepare the system

### Install dependencies

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y curl git nmap net-tools python3 python3-pip python3-venv openssh-server
```

### Set up a Python virtual environment

Ubuntu 23.10+ blocks system-wide pip installs (PEP 668). Use a venv instead:

```bash
mkdir -p /opt/netscan
python3 -m venv /opt/netscan/venv
/opt/netscan/venv/bin/pip install requests
```

### Enable SSH

```bash
sudo systemctl enable ssh
sudo systemctl start ssh
```

### Keep the notebook awake with the lid closed

```bash
sudo sed -i 's/#HandleLidSwitch=suspend/HandleLidSwitch=ignore/' /etc/systemd/logind.conf
sudo sed -i 's/#HandleLidSwitchExternalPower=suspend/HandleLidSwitchExternalPower=ignore/' /etc/systemd/logind.conf
sudo systemctl restart systemd-logind

sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target
```

### Install Tailscale

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
```

Install Tailscale on your other devices too. You'll access the homelab securely via its Tailscale IP — no port forwarding needed.

---

## Phase 2 — Telegram bot

1. Open Telegram and talk to [@BotFather](https://t.me/botfather)
2. Send `/newbot` and follow the prompts
3. Copy the **BOT_TOKEN** you receive
4. Send `/start` to your new bot, then open this URL in a browser to get your **CHAT_ID**:
   ```
   https://api.telegram.org/bot<YOUR_BOT_TOKEN>/getUpdates
   ```
   Look for `"id"` inside the `"chat"` object.

---

## Phase 3 — Configure and deploy the scanner

### Copy the script

```bash
cp scan.py /opt/netscan/scan.py
```

### Edit configuration

Open `/opt/netscan/scan.py` and set these three values at the top:

```python
SUBNET    = "192.168.1.0/24"   # your local subnet
BOT_TOKEN = "YOUR_BOT_TOKEN"
CHAT_ID   = "YOUR_CHAT_ID"
```

To find your subnet:

```bash
ip route | grep -v default
```

### Test manually

```bash
/opt/netscan/venv/bin/python3 /opt/netscan/scan.py
```

On first run, the script creates the baseline and sends you a Telegram message listing all detected hosts. Run it a second time to confirm the change-detection logic works (no alert should be sent if nothing changed).

### Schedule with cron

```bash
crontab -e
```

Add this line:

```
*/30 * * * * /opt/netscan/venv/bin/python3 /opt/netscan/scan.py >> /opt/netscan/scan.log 2>&1
```

---

## Phase 4 — Install OpenClaw

Check [openclaws.io](https://openclaws.io) for the latest install command. The general flow requires Node.js:

```bash
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.39.7/install.sh | bash
source ~/.bashrc
nvm install --lts

npm install -g openclaw
```

### Configure the LLM (OpenRouter — free)

When OpenClaw asks for API settings, use:

```
API base URL : https://openrouter.ai/api/v1
API Key      : <your OpenRouter key>
Model        : meta-llama/llama-3.3-70b-instruct:free
```

> The free tier allows 200 requests/day. At 30-minute scan intervals you use ~48/day, leaving plenty for manual queries.
> The free model list changes — check [openrouter.ai/models](https://openrouter.ai/models) filtered by "Free" if the model above is no longer available. Using `openrouter/free` as the model ID enables automatic routing to whichever free model is currently available.

### Connect Telegram

In the OpenClaw settings, add Telegram as a channel using your BOT_TOKEN.

### Add the network-scan skill

```bash
mkdir -p ~/.openclaw/skills/network-scan
cp SKILL.md ~/.openclaw/skills/network-scan/SKILL.md
```

Restart OpenClaw for the skill to be loaded. Confirm it's active by typing `/network-scan` in the TUI.

### Auto-start OpenClaw on boot

```bash
sudo nano /etc/systemd/system/openclaw.service
```

```ini
[Unit]
Description=OpenClaw Agent
After=network.target

[Service]
Type=simple
User=YOUR_USERNAME
ExecStart=/home/YOUR_USERNAME/.nvm/versions/node/REPLACE_WITH_NODE_VERSION/bin/openclaw
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Get the correct Node path with `which openclaw`, then:

```bash
sudo systemctl daemon-reload
sudo systemctl enable openclaw
sudo systemctl start openclaw
```

---

## Phase 5 — Hardening

### Restrict SSH to Tailscale only

```bash
sudo nano /etc/ssh/sshd_config
```

Add (replace with your actual Tailscale IP from `tailscale ip -4`):

```
ListenAddress 100.x.x.x
```

```bash
sudo systemctl restart ssh
```

Confirm you can still SSH in via Tailscale before closing the current session.

### Firewall

```bash
sudo apt install ufw -y
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow in on tailscale0 to any port 22
sudo ufw enable
```

### Brute-force protection

```bash
sudo apt install fail2ban -y
sudo systemctl enable fail2ban
sudo systemctl start fail2ban
```

---

## Usage

### Automatic alerts

The scanner runs silently every 30 minutes. You only receive a message when something changes:

```
🆕 New host detected: 192.168.1.47
Ports: 22/open/tcp//ssh, 80/open/tcp//http

⚠️ Hosts disconnected: 192.168.1.23
```

### On-demand queries via Telegram

Send a message to your bot:

```
You:   Which devices are connected right now?
Agent: Found 7 active hosts on 192.168.1.0/24: ...

You:   What does port 8000 open on a device mean?
Agent: Port 8000 is commonly used for ...
```

---

## Future improvements

- Use `-sV` for version detection on newly discovered hosts
- Containerize with Docker to isolate the agent from the host system
- Integrate with Shodan API to cross-reference known CVEs on public IPs
- Add a nightly full scan (`-A`) during low-traffic hours

---

## Project structure

```
homelab-netscan/
├── README.md          # This file
├── scan.py            # Scanner + baseline comparison + Telegram alerts
└── SKILL.md           # OpenClaw skill — copy to ~/.openclaw/skills/network-scan/
```

/opt/netscan/ (runtime, created automatically)
├── venv/              # Python virtual environment
├── scan.py            # Deployed script
├── baseline.json      # Saved network state
└── scan.log           # Cron output log
