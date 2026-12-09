# Manual test checklist

Run through this on the real setup (Windows 11 laptop on the TV, VLC, iPhone on the same Wi‑Fi) before relying on a new version. Tick each line.

## Setup
- [ ] `py -m pip install -r requirements.txt` finishes without errors.
- [ ] VLC web interface is on: <http://127.0.0.1:8080> shows VLC's page after entering the password.

## First run
- [ ] Start a video in VLC, then double‑click `run_seekbud.bat`.
- [ ] Seekbud asks for the VLC password, says **Connected to VLC (playing: …)**, and offers to save it. Answer **Y**.
- [ ] Windows Firewall prompt appears for Python. Tick **Private**, click **Allow**.
- [ ] A browser tab opens on the laptop showing a QR code and a `http://192.168.…:8765/?t=…` link.

## Phone
- [ ] iPhone camera scans the QR and Safari opens the remote page.
- [ ] Page shows the current time, total length and file name, and they tick along every second.
- [ ] **+10s** jumps the video forward about 10 seconds on the TV.
- [ ] **−10s** jumps back about 10 seconds.
- [ ] Tapping **+10s** five times quickly moves about 50 seconds, with no errors.
- [ ] **Play/Pause** pauses; label changes to **Resume**. Tapping again resumes.
- [ ] Works while another window (for example a browser) is focused on the laptop, not VLC.
- [ ] Phone screen locked and unlocked: page reconnects and shows the right time.

## Home Screen
- [ ] Safari **Share → Add to Home Screen**. Icon appears (orange play button).
- [ ] Close Seekbud, start it again, tap the Home Screen icon: remote works with no password prompt and no scan.

## Errors are friendly
- [ ] Close VLC while Seekbud runs: phone shows **Can't reach VLC. Is VLC open…** in red. Reopen VLC with a video: page recovers by itself.
- [ ] Stop Seekbud (Ctrl+C): phone shows **Can't reach Seekbud…**. Start it again: page recovers.
- [ ] Stop VLC playback (Stop button): phone shows **Nothing playing in VLC**; **Play** starts it again.
- [ ] Run `py -m seekbud --vlc-password wrong`: Seekbud says VLC rejected the password and exits.
- [ ] Start Seekbud twice: the second one says port 8765 is in use.

## Optional .exe
- [ ] `build_exe.bat` produces `dist\Seekbud.exe`; double‑clicking it behaves like the steps above.

Notes / problems found:
