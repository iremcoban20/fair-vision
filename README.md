# FAIR – Screen Freeze & Black Screen Monitor

FAIR watches a computer screen with image processing and detects **frozen screens**, **black screens** and **single-color screens** (white/blue screens, empty backgrounds). Results are written to a local SQLite database and exposed as JSON over a small HTTP API, so a mobile app can show live status, outage history and uptime reports.

It is designed for operations monitoring teams, digital signage and kiosk managers, and broadcast/media operators.

**Privacy by design:** FAIR never saves screenshots or recordings. Frames are analyzed in memory and discarded. Only status events (type, start, end) are stored.

> Status: the PC side (capture, analysis, API, database, demo) is working. The Android app is planned and not implemented yet.

## Architecture

```
PC (Windows, Python 3.10)                      Android phone (planned)
1. MSS screen capture                          1. Retrofit API client
2. OpenCV image analysis          Wi-Fi        2. Live status screen
3. Freeze / black / single-color  ---------->  3. Outage history
4. FastAPI (JSON)                 HTTP + JSON  4. Alert notifications
5. SQLite event log                            5. Uptime and outage reports
```

## How detection works

Every second a frame is captured and processed:

1. Downscale to 320x180, convert to grayscale, apply Gaussian blur
2. **Black screen:** mean brightness below `siyah_esik`
3. **Single color:** brightness standard deviation below `tek_renk_std`
4. **Freeze:**
   - absolute difference with the previous frame
   - threshold (`FARK_ESIK`) to get a binary change mask
   - **erosion** removes tiny changes (blinking cursor, clock), **dilation** restores real motion areas
   - the mask is split into a **3x3 grid**; a cell is "live" if enough pixels changed (`HUCRE_ESIK`)
   - if fewer than `min_canli_hucre` cells are live for `donma_sure` seconds, the screen is frozen

Detected states: `NORMAL`, `DONMA` (freeze), `SIYAH_EKRAN` (black screen), `TEK_RENK` (single color), `HATA` (capture/analysis error).

### Debounce and event timing

To avoid false alarms, states are confirmed before they are recorded:

- Black screen, single color and errors must last `onay_sure` seconds without interruption. Shorter glitches are ignored.
- Freeze needs no extra confirmation, `donma_sure` is already the waiting time.
- Returning to `NORMAL` must last `toparlanma_sure` seconds. In the `yayin` profile the screen must also show real motion during that time, so one short movement does not close a freeze event.
- Events are stored with the **real** start and end times, not the confirmation times, so durations and uptime stay accurate.

## Usage profiles

The same pipeline runs for every profile, only the thresholds differ. Select one with `AKTIF_PROFIL` in `config.py`.

| Profile | For | `donma_sure` | `min_canli_hucre` | `onay_sure` | `toparlanma_sure` |
|---|---|---|---|---|---|
| `yayin` | Broadcast, continuous video | 5 s | 3 | 3 s | 8 s |
| `tabela` | Digital signage, slides | 90 s | 2 | 5 s | 10 s |
| `kiosk` | Kiosks, mostly static screens | 300 s | 1 | 5 s | 10 s |
| `operasyon` | Dashboards, monitoring walls | 30 s | 2 | 5 s | 10 s |

These values are starting points and should be tuned on the real content. `donma_sure` must be longer than the longest time healthy content stays unchanged.

## Installation

Requirements: Python 3.10+ (developed and tested on Windows 10/11).

```
python -m pip install -r requirements.txt
```

## Running

```
python main.py     # monitoring + API + database
python demo.py     # image processing demo, press q to quit
```

- `main.py` starts the monitoring thread and the API on `http://0.0.0.0:8000`. Interactive API docs: `http://localhost:8000/docs`.
- On first start Windows Firewall asks for permission for port 8000. Allow private networks so a phone can connect.
- Do not use `reload=True`, it would start the monitoring loop twice.
- Logs go to the terminal and to `fair.log` (rotating, 1 MB x 3).

### Demo

`demo.py` shows the six stages of the pipeline live (original, gray + blur, frame difference heat map, threshold, erosion, dilation + 3x3 grid) with brightness, contrast, live-cell and idle-time indicators. The demo window is excluded from screen capture (Windows API), so it does not capture itself. If that is not supported it falls back to monitoring the top-left 16:9 area. Resize the window by dragging its corner, true full-screen can produce a blank capture.

The demo shows the instant decision, `main.py` records the confirmed decision after the debounce times above.

## API

| Endpoint | Description |
|---|---|
| `GET /status` | Current state: `durum`, `son_kontrol` (last check, Unix time), `son_olay` (last event) |
| `GET /events?limit=50` | Latest events: `id`, `tur`, `baslangic`, `bitis` (Unix time, `null` while ongoing) |
| `GET /report?saat=24` | Report for the last N hours: `kesinti_sayisi`, `toplam_kesinti_sn`, `uptime_yuzde` |

Example:

```json
{
  "durum": "NORMAL",
  "son_kontrol": 1797589500.12,
  "son_olay": { "tur": "DONMA", "zaman": 1797589400.5 }
}
```

`uptime_yuzde = 100 * (1 - total outage time / window)`. Time while FAIR itself is not running is not measured.

## Configuration (`config.py`)

| Setting | Meaning |
|---|---|
| `AKTIF_PROFIL` | Active profile name |
| `MONITOR_NO` | Monitor to watch (1 = primary) |
| `BOLGE` | Capture region, `None` = whole monitor |
| `IZGARA` | Grid size, default `(3, 3)` |
| `HUCRE_ESIK` | Percent of changed pixels that makes a grid cell live |
| `FARK_ESIK` | Pixel difference that counts as a change |
| `SUNUM_MODU` | `True` watches only the top-left 16:9 area (for single-monitor presentations) |

## Project structure

| File | Purpose |
|---|---|
| `main.py` | Monitoring loop in a thread + FastAPI server, logging, error recovery |
| `capture.py` | Screen capture with MSS |
| `analyzer.py` | Black screen, single color and freeze detection |
| `debounce.py` | State confirmation filter |
| `state.py` | Thread-safe current status |
| `database.py` | SQLite event log and reports |
| `api.py` | FastAPI endpoints |
| `config.py` | Profiles and settings |
| `demo.py` | Six-panel image processing demo |

## Known limitations

- A screen that is legitimately static cannot be told apart from a frozen one by image analysis alone. Use the profile and `donma_sure` that match the content. On kiosks, black and single-color detection is the most reliable signal.
- The API has no authentication, run it only on trusted networks.
- Checks run once per second, so events shorter than that can be missed.
- No automated tests yet.

## Roadmap

- Add profile name and analysis metrics (brightness, contrast, live cells) to `/status`
- Android app (Kotlin, Retrofit): live status, history, reports, notifications
- Start-up profile option (`--profil`), device name for multi-screen setups
- Authentication for the API