# Seekbud

Couch remote for VLC on Windows: scan a QR code and seek or play/pause from your phone over Wi‑Fi.

Your laptop plays a video on the TV over HDMI. Seekbud runs a tiny web server on the laptop and shows a QR code. Scan it with your iPhone and Safari opens a page with three big buttons: **back 10 s**, **play/pause**, **forward 10 s**. No app to install on the phone, no account, nothing leaves your home network.

<p align="center"><img src="docs/phone.png" width="260" alt="Phone remote page"></p>

It talks to VLC through VLC's own built‑in web interface, not by faking key presses, so it works even when VLC isn't the focused window.

## What you need

- Windows 11 laptop with **VLC 3.x** and **Python 3.10+** (Python 3.12 or 3.13 is fine).
- iPhone (or any phone with a browser) on the **same Wi‑Fi** as the laptop.

## One‑time setup

### 1. Turn on VLC's web interface

1. Open VLC. Go to **Tools → Preferences**.
2. Bottom‑left, under **Show settings**, choose **All**.
3. In the left tree open **Interface → Main interfaces**. On the right tick **Web**.
4. In the left tree expand **Main interfaces** and click **Lua**. Under **Lua HTTP**, type a **Password** (anything you like, for example `couch123`). Leave the other boxes alone.
5. Click **Save**, then **close and reopen VLC**. The setting only takes effect after a restart.

Check it works: with VLC open, visit <http://127.0.0.1:8080> in the laptop's browser. Leave the user name empty and type the password. You should see VLC's own web page. If you do, Seekbud will work.

> VLC listens on port **8080** by default. If something else already uses 8080, change it in the same All settings view: type `http port` into the search box at the top, set **HTTP server port** (under Input / Codecs), save and restart VLC, then start Seekbud with `--vlc-port <number>`. Seekbud remembers it.
>
> When VLC first turns on its web interface Windows may ask about VLC and the firewall. Seekbud talks to VLC on the same laptop, so you can click **Cancel** for VLC.

### 2. Get Seekbud

```powershell
git clone https://github.com/lukitacode/Seekbud.git
cd Seekbud
py -m pip install -r requirements.txt
```

(If `py` isn't found, use `python` instead.) The only dependency is the small `qrcode` package.

## Every time you watch

1. Start your video in VLC and put it full screen on the TV as usual.
2. Start Seekbud: double‑click **`run_seekbud.bat`**, or in a terminal run `py -m seekbud`.
3. The first time, Seekbud asks for the VLC password from step 1 and offers to remember it.
4. A browser tab opens on the laptop with a big QR code (it is also printed in the terminal window). Point the iPhone camera at it and tap the link.
5. Use the buttons. Keep the Seekbud window open (you can minimise it). Close it or press **Ctrl+C** to stop.

**First run only: Windows Firewall.** Windows will ask whether Python may communicate on networks. Tick **Private networks**, untick Public, and click **Allow**. Without this your phone can't reach the laptop. See [Troubleshooting](#troubleshooting) if you clicked the wrong thing.

**Tip: Add to Home Screen.** In Safari tap **Share → Add to Home Screen**. Next time just start Seekbud on the laptop and tap the icon; no scanning needed. The link keeps working as long as the laptop's Wi‑Fi address doesn't change (see Troubleshooting).

## How the password is handled

Seekbud looks for the VLC password in this order and uses the first it finds:

1. `--vlc-password <password>` on the command line
2. the `SEEKBUD_VLC_PASSWORD` environment variable
3. the saved value in `%APPDATA%\Seekbud\config.json`
4. otherwise it asks, and offers to save it there

The config file is plain text in your own user folder. It also holds the random access code that goes into the QR link, so only phones that scanned the code can press the buttons. Run `py -m seekbud --forget` to wipe the saved password and make a new access code (you'd then re‑scan and re‑add the Home Screen icon).

## Options

| Option | What it does |
| --- | --- |
| `--jump 5` | seconds per seek press (default 10) |
| `--port 8766` | port for the phone page (default 8765) |
| `--vlc-port 9090` | VLC web interface port (default 8080, remembered) |
| `--vlc-password ...` | VLC password for this run |
| `--host-ip 192.168.1.20` | laptop address to put in the QR code, if Seekbud guesses wrong |
| `--no-browser` | don't open the QR page on the laptop |
| `--forget` | clear saved password and make a new phone link |

## Troubleshooting

| You see | Fix |
| --- | --- |
| Phone says **"Can't reach VLC. Is VLC open…"** | Open VLC. If it is open, redo step 1 and remember to restart VLC. Check <http://127.0.0.1:8080> works on the laptop. |
| Seekbud says **"VLC rejected the password"** | The password doesn't match VLC's Lua HTTP password. Run `py -m seekbud --forget` and type it again. |
| Phone page never loads / spins | 1) Phone and laptop on the same Wi‑Fi (not the phone on mobile data or a guest network). 2) Windows Firewall: open **Windows Security → Firewall & network protection → Allow an app through firewall → Change settings**, find **Python** and tick **Private**. 3) **Settings → Network & internet → Wi‑Fi → (your network)** must be set to **Private network**, not Public. |
| QR link has `127.0.0.1` or a strange address (for example from a VPN) | Find the Wi‑Fi address with `ipconfig` (the IPv4 address under *Wireless LAN adapter Wi‑Fi*) and start with `--host-ip <that address>`. |
| Home Screen icon stopped working after a few days | The router gave the laptop a new address. Scan the new QR and re‑add it, or reserve a fixed address for the laptop in your router settings. |
| **"Couldn't start on port 8765"** | Seekbud is already running in another window. Close it, or use `--port 8766`. |
| Phone says **"Scan the QR code again"** | The access code changed (you ran `--forget`). Scan the new QR. |

## Optional: build a double‑click Seekbud.exe

Double‑click **`build_exe.bat`**. It installs PyInstaller and produces `dist\Seekbud.exe`, which runs without Python. Windows SmartScreen may warn the first time because the file isn't signed: click **More info → Run anyway**. Running from Python (above) remains the main, tested way.

## Testing

Automated tests run against a fake VLC, so they need neither VLC nor a phone:

```powershell
py -m pip install -r requirements-dev.txt
py -m pytest
```

They also run on GitHub Actions on Windows and Linux for every push. Before relying on a new version, go through the short [manual test checklist](docs/manual-test-checklist.md) with the real laptop, TV and iPhone.

## How it works

```
iPhone Safari ──Wi‑Fi──▶ Seekbud (laptop, port 8765) ──localhost──▶ VLC web interface (port 8080)
   buttons                 checks access code,                      /requests/status.json?command=seek&val=+10s
                           forwards the command                     /requests/status.json?command=pl_pause
```

- `seekbud/vlc.py`: small client for VLC's HTTP interface
- `seekbud/server.py`: the web server the phone talks to
- `seekbud/static/`: the phone page, the QR page and Home Screen icons
- `seekbud/app.py`: start‑up, password, QR code

## Roadmap

- **Phase 1 (this version):** ±10 s seek, play/pause, QR code, Add to Home Screen.
- **Phase 2:** volume, fullscreen toggle, a seek bar to drag to any point in the video.
- Later ideas: configurable jump buttons on the page (for example ±5 s and ±30 s), next/previous file, subtitle and audio track switching.

Personal project, not for sale.
