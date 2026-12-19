<h1 align="center">Chess — Obsidian &amp; Ivory</h1>

<p align="center"><strong>A chess desktop painted in code — GTK 4 and Cairo, a built-in engine, recorded jazz and classical, and an English/Italian interface, all in pure Python.</strong></p>

<p align="center">
  <img src="docs/media/badge-python-gtk4.svg" alt="Python / GTK4" height="28">
  &nbsp;
  <img src="docs/media/badge-cairo-art.svg" alt="Procedural Cairo art" height="28">
  &nbsp;
  <img src="docs/media/badge-english-italiano.svg" alt="English / Italiano" height="28">
  &nbsp;
  <img src="docs/media/badge-browser-3d.svg" alt="3D browser build" height="28">
</p>

<p align="center">
  <a href="docs/media/hero-start.png">
    <img src="docs/media/hero-start.png" alt="Chess — Obsidian &amp; Ivory on Linux showing the opening position: a walnut board with obsidian and ivory sculpted pieces, the Chess wordmark, a Club difficulty badge, and the move list." width="100%">
  </a>
</p>

<p align="center">
  <a href="docs/media/demo.mp4">
    <img src="docs/media/demo.gif" alt="Animated walkthrough: playing 1.e4 against the Club engine, flipping the board, switching the interface to Italian, opening the Music dialog, selecting Jazz, and closing the dialog." width="900">
  </a>
</p>
<p align="center"><em>Play 1.e4 against the engine, flip the board, switch language, and pick a Jazz track — <a href="docs/media/demo.mp4">watch the 9-second MP4</a>.</em></p>

<p align="center">
  <a href="#what-it-does">What it does</a> ·
  <a href="#visual-gallery">Visual gallery</a> ·
  <a href="#under-the-hood">Under the hood</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#controls">Controls</a> ·
  <a href="#browser-build">Browser build</a> ·
  <a href="#good-to-know">Good to know</a>
</p>

## What It Does

**Chess — Obsidian & Ivory** is a desktop chess game for Linux written in pure Python. A GTK 4 window hosts a Cairo drawing area, and every visible part of the game — the walnut board, the ivory and obsidian Staunton pieces, the brass frame and coordinates, the sidebar, the promotion picker, and the music dialog — is generated at runtime from vector geometry. There is no web view and no bitmap game art.

The game ships with its own complete rules engine, a three-level computer opponent, undo, SAN move history, an evaluation bar, and a small soundtrack player. The same repository also contains a browser build with a real-time 3D board; it mirrors the rules, engine levels, move list, promotion picker, recorded music and language choice in its own JavaScript implementation.

### A board painted in code

- **Sculpted pieces.** Ivory and obsidian Staunton sets are built from Bezier paths in `art.py`, shaded with a top-light gradient, a specular glint, a core shadow, and a contact shadow that widens and fades as a piece is lifted.
- **A warm playing surface.** A walnut board under one directional light, a gold-hairline frame, brass corner pins, bevel highlights, and in-frame rank and file coordinates.
- **No bitmap pieces.** The desktop app's board, pieces, and interface are drawn procedurally, so the board scales cleanly with the window; artwork is not loaded from image files at runtime.
- **Move feedback.** A lifting-arc animation for moves (the king *and* rook on castling), legal-move beads, capture rings, a last-move wash, a breathing check halo, cursor changes, and a promotion picker.

### Complete rules, held to perft

- **Legal move generation** including castling, en passant, and promotion; check, checkmate, and stalemate detection; SAN notation; and draw detection for the fifty-move rule, threefold repetition, and insufficient material.
- **Verified against standard perft counts** across six reference positions, including Kiwipete (97,862 nodes at depth 3).
- **Legible state.** The sidebar names the side to move, explains check and counts legal replies, highlights the last move, shows the move list and evaluation bar, and reports checkmate or a drawn result. The checked king's square pulses red.
- **A clean undo.** Undo works even while the engine is thinking, and a search that returns after the position changed is discarded rather than applied.

### A built-in engine that stays out of the way

- **Three strengths plus two players.** Casual, Club, and Master use iterative-deepening alpha-beta search with piece-square tables, MVV-LVA move ordering, and quiescence search. The **2P** segment turns the opponent off for two-player play.
- **Background search.** The engine runs on a worker thread and hands results back through the GLib main loop. It yields the GIL every 64 nodes, and hover-only repaints are deferred while it searches, so the window keeps painting during a long think.
- **Readable output.** Evaluations appear on the bar, the engine's move is added to the SAN list, and the side panel shows whose turn it is.

### Music, language, and feedback

- **Move cues and a soundtrack.** Moves, captures, castling, checks, promotions, wins, selections, rejects, and undos each have a synthesised cue. The **Now playing** strip opens a Music dialog with **Off**, **Jazz**, **Classical**, and the original synthesised **Ivory Avenue**, plus shuffle, **Next**, an independent 0–100 volume, and track credits.
- **Recorded music is local.** Ten Ogg recordings live under `web/assets/music` and are shared with the browser build. Metadata and credits come from [`web/assets/music/CREDITS.txt`](web/assets/music/CREDITS.txt); dropping another audio file into either genre folder is picked up on the next launch.
- **English or Italian.** English is the default. Use the **EN/IT** chip in the sidebar (or `L`) to switch immediately, or start with `--language it`. The choice is remembered. The sidebar, buttons, hints, result card, promotion prompt, music dialog, and move notes all switch.
- **Optional audio.** Playback backends are detected at runtime; a machine with no audio player still runs the game silently.

### Fast at every size

A single drawing API is painted by two backends: **Cairo** in the GTK window and **Pillow** for offline previews. The `PaintCache` under the Cairo backend keeps three things warm — Pango layouts, piece sprites, and whole-window chrome — so the board repaints quickly during animation and the check pulse, and cache keys include the device scale so HiDPI stays crisp.

## Visual Gallery

| Opening position | White is in check |
| :---: | :---: |
| [![Opening position](docs/media/hero-start.png)](docs/media/hero-start.png) | [![Middlegame check](docs/media/middlegame-check.png)](docs/media/middlegame-check.png) |
| **An opening you can settle into.** The Club engine waits on White beside the board, move list, evaluation bar, soundtrack strip, and difficulty segments. | **Check, with the reason spelled out.** After 1.e4 e5 2.Nf3 Nc6 3.Bc4 Bc5 4.c3 Nf6 5.d4 exd4 6.cxd4 Bb4+, the sidebar says White is in check and counts all legal replies; the king's square pulses red. |

| Promotion picker | Italian interface, jazz selected |
| :---: | :---: |
| [![Promotion picker](docs/media/promotion.png)](docs/media/promotion.png) | [![Music dialog in Italian](docs/media/music-language.png)](docs/media/music-language.png) |
| **Promotion is a choice.** A pawn on the seventh rank opens the modal picker — queen, rook, bishop, or knight — with the board dimmed behind it. Loaded FEN positions start with an empty move list by design. | **Due lingue, una partita.** The UI switches to Italian without a restart; the Music dialog shows the selected Jazz source, the current track's composer and performer, and the independent volume control. |

## Under the Hood

```text
GTK 4 window (app.py)
  │  input, keyboard, animation pulses, engine dispatch, promotion and music modals
  ├── ui.py / ui_sidebar.py ── layout and scene painting
  │        └── art.py ── Bezier piece geometry and palettes
  │        └── cairo_backend.py ── CairoCanvas + PaintCache
  └── controller.py ── game state, selection, undo, promotion
           ├── chesslib.py ── move generation, SAN, results, perft
           ├── ai.py ── iterative-deepening alpha-beta (worker thread)
           ├── i18n.py + preferences.py ── English/Italian catalogue and settings
           └── sound.py + music_library.py ── cues, library scan, playback workers
```

| Layer | Where it lives | Responsibility |
| --- | --- | --- |
| Shell & input | `chess_app/app.py` | GTK 4 window and header bar, click/keyboard handling, animation timer, check pulse, engine thread dispatch, CLI |
| Layout & painting | `chess_app/ui.py`, `ui_sidebar.py`, `art.py`, `canvas.py`, `cairo_backend.py` | Board geometry, piece definitions, sidebar and modals, backend-neutral Canvas, Cairo renderer and PaintCache |
| Game state | `chess_app/controller.py` | Selection, legal-move plumbing, move history, undo, promotion, two-player mode, result state |
| Rules | `chess_app/chesslib.py` | Move generation, castling, en passant, promotion, SAN, check/checkmate/stalemate, draws, perft |
| Engine | `chess_app/ai.py` | Three search levels, piece-square tables, quiescence, GIL-friendly worker search |
| Language & prefs | `chess_app/i18n.py`, `preferences.py` | EN/IT catalogue, language switching, persisted settings |
| Sound & music | `chess_app/sound.py`, `music_library.py` | Cue synthesis, Ivory Avenue render, Ogg library scan, shuffle, playback backends |
| Browser build | `web/`, `server.py`, `tests_web/` | Three.js 3D board, JavaScript rules/engine ports, stdlib loopback server |
| Tests | `tests/`, `scripts/run_tests.sh`, `scripts/run_web_tests.sh` | Perft, AI, controller, i18n, GTK input smoke, logging, sound, music; web parity and browser end-to-end suites |

**Tech stack.** Python 3.10+, GTK 4.6+ (verified on GTK 4.18.6), PyGObject 3.50, pycairo 1.27, and Pango. The desktop app has no framework beyond the system GTK stack and no third-party Python packages. The browser build is plain ES modules with vendored Three.js and a Python standard-library HTTP server.

The browser build's presentation layer is separate: its board is a real-time Three.js scene with sculpted meshes, studio lighting, soft shadows and reflections, while the desktop paints the same 2D scene with Cairo. The browser's rules and AI are JavaScript ports in `web/js/chess.js` and `web/js/ai.js`; both rules engines are held to the same six perft reference positions.

## Quick Start

**Prerequisites**

- Ubuntu 22.04+ / Debian 12+ (GTK 4.6+), or another distribution with GTK 4 and Python 3.10+
- Python packages: `python3-gi`, `python3-gi-cairo`, and `gir1.2-gtk-4.0`
- Optional music support: `gir1.2-gstreamer-1.0`, `gstreamer1.0-plugins-base`, `gstreamer1.0-plugins-good` (or `gst-play-1.0` / `ffplay` as a fallback)

```bash
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0
# optional: recorded jazz and classical through GStreamer
sudo apt install gir1.2-gstreamer-1.0 gstreamer1.0-plugins-base gstreamer1.0-plugins-good
```

**Run from source**

```bash
cd /path/to/Chess-GTK
./scripts/run.sh
# or launch the same module directly
/usr/bin/python3 -m chess_app.main
```

`scripts/run.sh` prefers `/usr/bin/python3`, where Debian and Ubuntu install PyGObject. The demo images and video were captured from this desktop build under X11/Xvfb at 2× scale.

**Build and install the .deb**

```bash
./scripts/build_deb.sh
sudo apt install ./dist/chess-obsidian-ivory_1.7.0_all.deb
```

Use `apt` rather than `dpkg -i` so dependencies are resolved; plain `dpkg` leaves the package unconfigured until `sudo apt-get -f install`. The package installs the desktop launcher `chess-obsidian-ivory` and the browser launcher `chess-obsidian-ivory-web`. A prebuilt 1.7.0 package may already be present in `dist/`; that directory is git-ignored, so rebuild it if it is missing.

**Command line**

| Option | Effect |
| --- | --- |
| `--fen "FEN"` | Start from any position. Capture history is not reconstructed, so the move list starts empty. |
| `--difficulty` | Computer strength: `casual`, `club`, or `master` |
| `--mode` | Opponent: `ai` or `human` |
| `--language` | Interface language: `en` or `it` (English is the default) |
| `--flip` | Start with Black at the bottom |
| `--mute` | Start with move cues and music silent |
| `--debug`, `--trace`, `--log-file PATH`, `--no-log`, `--quiet` | Logging controls; see Good to Know |

**Tests**

```bash
./scripts/run_tests.sh          # perft, AI, controller, i18n, GTK input, logging, sound, music
python3 tests/test_perft.py 4   # deeper perft check
```

The desktop suites are standalone Python scripts — no test framework is required — and all eight currently pass. The browser suites are separate:

```bash
./scripts/run_web_tests.sh      # perft parity (depth 3), engine, language, music/server, browser e2e
./scripts/run_web_tests.sh 4    # deeper perft
```

The browser end-to-end suite drives a real headless Chromium over the DevTools protocol and is skipped when no Chromium is installed (set `CHROMIUM=/path/to/chromium` to choose one); the music and library checks need Node.js.

## Controls

| Action | Input |
| --- | --- |
| Select / move | Left click |
| Deselect | `Esc`, or click the piece again |
| New game | **New game** button, or `N` |
| Undo | **Undo** button, or `U` (works while the engine thinks) |
| Flip board | **Flip** button, or `F` |
| Language | **EN/IT** chip in the sidebar, or `L` |
| Strength | **Casual / Club / Master** segments |
| Two-player | **2P** segment |
| Music mute/unmute | **Music** chip |
| Choose Off / Jazz / Classical / Ivory Avenue | **Now playing** strip → Music dialog |
| Next recording | **Next** in the Music dialog |
| Music volume | Slider in the Music dialog |
| Move cues on/off | Speaker chip, or `M` |

The browser build adds drag-and-drop moves, orbit, wheel/pinch zoom, and touch feedback; its controls are described below.

## Browser Build

The same game runs in a browser, with the same rules, engine strengths, move list, evaluation bar, promotion picker, recorded music, and English/Italian interface.

```bash
./scripts/run_web.sh --no-browser        # http://127.0.0.1:8787/
./scripts/run_web.sh --no-browser --port 9000
```

Installed from the .deb, the same thing is `chess-obsidian-ivory-web` (menu entry **Chess — Obsidian & Ivory (Web)**). The server binds **127.0.0.1 only**; there is no `--bind` option and it makes no outbound connections, so the game is not exposed to the network. Nothing is fetched at runtime: the Three.js scene, generated piece models, Ogg recordings, and ES modules are all local.

The board is a 3D Three.js scene with soft shadows and reflections; on wide screens the control panel docks beside it and below 900 px it stacks underneath. Drag a piece to move it, or tap to select. Orbit with left-drag on empty board space or the right button, zoom with the wheel or a pinch, and reset the view with **Reset view** or `R`; touch taps flash the square and trigger haptics where the platform supports them. The browser uses a Web Worker for the engine. Early browser checks can use the documented query parameters:

| Query | Effect |
| --- | --- |
| `?fen=<FEN>` | Start from a position |
| `?difficulty=` | `casual`, `club`, `master`, or `human` |
| `?flip=1` | Black at the bottom |
| `?lang=` | `en` or `it` (remembered) |
| `?moves=e2e4,e7e5` | Replay moves on load |
| `?probe=1` | Log a pixel census after each paint |

## Good to Know

- **Audio is optional.** Move cues are synthesised once into 44.1 kHz mono WAVs and played by whichever of `paplay`, `pw-play`, `aplay`, `ffplay`, or `play` is available. Music prefers GStreamer through `gi`, then `gst-play-1.0`, then `ffplay`; volume changes live on GStreamer. If no backend exists, the game runs silently and the debug log records why.
- **State and logs live under your account.** Preferences (`settings.json`), the debug log (`debug.log`, rotating at 4 MB with one backup), and generated sound files live in `~/.local/state/chess-obsidian-ivory/`. Logging is verbose by default; use `--no-log`, `--quiet`, `--log-file ~/chess.log`, `--trace`, or `CHESS_LOG=info` to change it.
- **FEN positions are positions, not games.** `--fen` loads the board and side to move; it deliberately does not invent capture history or move list entries. The material number still describes the imbalance.
- **Checked on X11, not everywhere.** The desktop app has been verified on X11 (including Xvfb at 2× scale) with GTK 4.18.6, PyGObject 3.50, and pycairo 1.27; Wayland, fractional HiDPI scaling, and touch input have not been exercised.
- **Missing the Cairo bridge is diagnosed.** A blank window with `Couldn't find foreign struct converter for 'cairo.Context'` means `python3-gi-cairo` is missing; the app checks for this at startup and prints the package names instead of leaving a blank window.
- **Where the screenshots come from.** `docs/media/` holds the tracked screenshots and demo; they are captured from the real desktop app. The `preview/` and `tools/` folders are local-only, git-ignored development helpers.
- **Music credits.** The recordings are part of the repository and the installed package; metadata and performer credits live in [`web/assets/music/CREDITS.txt`](web/assets/music/CREDITS.txt), and the Music dialog's **Music credits** action opens that file.

## License

MIT.
