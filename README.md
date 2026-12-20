<h1 align="center">Chess — Obsidian &amp; Ivory</h1>

<p align="center"><strong>A real-time 3D chess board — sculpted pieces under studio lighting, direct drag-and-drop play, a built-in engine, recorded jazz and classical, and an English/Italian interface — alongside a native GTK 4 desktop build that shares the same rules and music.</strong></p>

<p align="center">
  <img src="docs/media/badge-webgl-3d.svg" alt="Three.js / WebGL" height="28">
  &nbsp;
  <img src="docs/media/badge-python-gtk4.svg" alt="Python / GTK4" height="28">
  &nbsp;
  <img src="docs/media/badge-jazz-classical.svg" alt="Jazz / Classical" height="28">
  &nbsp;
  <img src="docs/media/badge-english-italiano.svg" alt="English / Italiano" height="28">
</p>

<p align="center">
  <a href="docs/media/hero-3d-start.png">
    <img src="docs/media/hero-3d-start.png" alt="Chess — Obsidian &amp; Ivory 3D WebGL build showing the opening position: a walnut board with obsidian and ivory sculpted pieces under studio lighting, the Chess wordmark, opponent controls, and the move list." width="100%">
  </a>
</p>

<p align="center">
  <a href="docs/media/demo.mp4">
    <img src="docs/media/demo.gif" alt="Animated walkthrough: selecting and moving pieces on the 3D board, orbiting the camera, opening the Music sheet, and switching the interface to Italian." width="900">
  </a>
</p>
<p align="center"><em>Select and move pieces, orbit the board, toggle the Music sheet, and switch language — <a href="docs/media/demo.mp4">watch the 11-second MP4</a>.</em></p>

<p align="center">
  <a href="#what-it-does">What it does</a> ·
  <a href="#visual-gallery">Visual gallery</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#controls">Controls</a> ·
  <a href="#under-the-hood">Under the hood</a> ·
  <a href="#good-to-know">Good to know</a>
</p>

## What It Does

**Chess — Obsidian &amp; Ivory** is a complete chess game with two front ends in one repository. The 3D web build is a real-time Three.js scene: a walnut board in a rounded, gilded frame, sculpted piece meshes with ivory and obsidian finishes, three-point studio lighting, soft shadows, reflections, and a camera you can orbit and zoom. The GTK 4 desktop build paints the same game with Cairo instead. Both carry the full ruleset, the same engine strengths, SAN move list, evaluation bar, promotion picker, recorded music library, and English/Italian interface.

### A 3D board you can walk around

- **Sculpted pieces, local assets.** The browser loads `web/assets/pieces.glb` locally, dresses each piece in clearcoat ivory or obsidian, and sets them on a procedurally textured walnut board. The frame, corner bevels, and board grain are generated in code — no bitmap board art.
- **Studio lighting.** `web/js/scene3d.js` combines a warm key light, a cool fill, a rim light, and a soft hemisphere fill with a studio environment map, ACES tone mapping, and PCF soft shadows. The board and pieces cast contact shadows as they move.
- **Direct manipulation.** Drag a piece to move it, or click/tap to select. Legal destinations appear as green markers, captures as gold rings, the last move gets a warm wash, the selected square glows gold, and a checked king pulses red. Moves glide with a lift, captures sink away, castling moves the rook, and promotion opens a four-piece picker.
- **Look around.** Drag empty board space to orbit, use the wheel or a pinch to zoom, and recenter with **Reset view** or `R`. **Flip** or `F` swaps sides. The camera eases between targets and keeps the scene usable down to narrow layouts.
- **A responsive shell.** On wide screens the control panel docks beside the board; below 900 px it stacks underneath. Touch taps flash the square and trigger haptics where the platform supports them.

### Rules, engine, and state

- **Full ruleset.** Legal move generation, castling, en passant, promotion, check, checkmate, stalemate, fifty-move draw, threefold repetition, insufficient material, SAN notation, and captured-material accounting.
- **Perft parity.** The Python and JavaScript rules engines are both checked against the same six reference positions, including Kiwipete. The browser suite verifies parity at depth 3 by default and can be asked for deeper runs.
- **A useful opponent.** Casual, Club, and Master use iterative-deepening alpha-beta search with piece-square tables, MVV-LVA move ordering, and quiescence search. The **2P** segment turns the engine off for two-player play. The browser runs its search in a Web Worker so the board keeps painting while it thinks.
- **Readable state.** The sidebar shows turn, evaluation, captured material, the numbered SAN move list, checks, results, and undo. Moves can be undone even while the engine is searching, and stale search results are discarded if the position has changed.

### Soundtrack, language, and feedback

- **A soundtrack with variety.** The Music sheet offers **Off**, **Jazz**, **Classical**, and the synthesised **Ivory Avenue**. Jazz and Classical are ten local Ogg recordings scanned from `web/assets/music`; Ivory Avenue is a 32-bar loop scheduled live in the browser. The sheet holds the mode switch, **Next**, an independent volume control, and a link to the track credits.
- **Shared recordings.** The desktop build reads the same `web/assets/music` folder. Dropping another Ogg, MP3, or FLAC file into either genre folder is picked up on the next library scan — no code change.
- **English or Italiano.** A language selector in the sidebar switches the whole interface immediately; the choice is remembered in `localStorage`, and `?lang=it` selects it on load. Buttons, status lines, hints, results, the promotion prompt, the music sheet, and move labels all switch. The desktop build has the same catalogue with its own persisted preference.
- **Feedback that stays local.** Move, capture, check, castle, promotion, win, selection, reject, and undo cues are synthesised in the app. Audio is optional: a browser without audio output, or a desktop machine with no playback backend, still runs the game silently.

### The twin desktop build

- **GTK 4 and Cairo.** The desktop window is a native GTK 4 app whose board, pieces, sidebar, promotion picker, and music panel are drawn procedurally from vector geometry. There is no web view and no bitmap game art.
- **Same game, same music.** It shares the ruleset, opponent levels, undo, SAN history, evaluation, language catalogue, and recorded music with the 3D build. A `.deb` package installs both the desktop launcher and a browser launcher.

## Visual Gallery

| 3D opening position | 3D middlegame |
| :---: | :---: |
| [![3D opening position](docs/media/hero-3d-start.png)](docs/media/hero-3d-start.png) | [![3D middlegame with legal move markers](docs/media/gameplay-3d.png)](docs/media/gameplay-3d.png) |
| **The board, with room to breathe.** The opening position under studio lighting, with the camera pulled back to show the full frame, the opponent controls, and the move list. | **A Sicilian middlegame, move by move.** After eleven moves the white queen is selected, showing legal destinations and a capture ring alongside the last-move highlights, captured material, evaluation, and SAN history. |

| Music and language | Check in 3D |
| :---: | :---: |
| [![Music sheet in Italian over the 3D board](docs/media/music-language-3d.png)](docs/media/music-language-3d.png) | [![White is in check on the 3D board](docs/media/endgame-or-check-3d.png)](docs/media/endgame-or-check-3d.png) |
| **Soundtrack and language.** The Music sheet shows Off, Jazz, Classical, and Ivory Avenue while the Italian sidebar shows the language selector and translated controls. | **Check, with the reason spelled out.** After 1.e4 e5 2.Nf3 Nc6 3.Bc4 Bc5 4.c3 Nf6 5.d4 exd4 6.cxd4 Bb4+, White is in check; the king square glows red and the move list keeps the whole line. |

## Quick Start

**Prerequisites**

- **3D web build:** Python 3.10+ and a current browser with WebGL 2. There is no package install or build step — Three.js, the GLB set, styles, and recordings are served directly from `web/`, and the server uses only the Python standard library.
- **GTK 4 desktop build:** Ubuntu 22.04+ / Debian 12+ or another distribution with GTK 4.6+ and Python 3.10+. The desktop needs PyGObject and pycairo; GStreamer packages are optional and enable recorded music with live volume.

```bash
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0
# optional: recorded jazz and classical through GStreamer
sudo apt install gir1.2-gstreamer-1.0 gstreamer1.0-plugins-base gstreamer1.0-plugins-good
```

### Run the 3D web build

```bash
cd /path/to/Chess-GTK
./scripts/run_web.sh               # serve and open a local tab
./scripts/run_web.sh --no-browser  # print the loopback URL only
./scripts/run_web.sh --port 9000
```

`server.py` binds **loopback only** and prints the URL it serves (default port 8787). There is no `--bind` option and the app makes no outbound connections. It serves the static `web/` tree, scans `web/assets/music` for the `/api/music` manifest, and supports byte-range requests for the recordings. `--quiet`, `--port-file PATH`, and `--new-port` are available for scripted runs.

### Run the GTK 4 desktop build

```bash
cd /path/to/Chess-GTK
./scripts/run.sh
# or launch the same module directly
/usr/bin/python3 -m chess_app.main
```

`scripts/run.sh` prefers `/usr/bin/python3`, where Debian and Ubuntu install PyGObject.

### Build and install the .deb

```bash
./scripts/build_deb.sh
sudo apt install ./dist/chess-obsidian-ivory_1.7.0_all.deb
```

Use **`apt`**, not `dpkg -i`: plain `dpkg` does not install dependencies and leaves the package half-configured. If that already happened, repair it with `sudo apt-get -f install`. The package installs the desktop launcher `chess-obsidian-ivory` and the browser launcher `chess-obsidian-ivory-web`. A prebuilt package may already be present in `dist/`; that directory is git-ignored, so rebuild it if it is missing.

### Tests

```bash
./scripts/run_web_tests.sh      # rules parity, engine, language, music/server, browser e2e
./scripts/run_web_tests.sh 4    # deeper perft
./scripts/run_tests.sh          # desktop rules, AI, controller, i18n, input, logging, sound
```

Both suites are standalone and need no test framework. The browser end-to-end tests drive a real headless Chromium over the DevTools protocol and are skipped when no Chromium is installed (`CHROMIUM=/path/to/chromium` selects one); the music and library checks need Node.js.

**Web query parameters**

| Query | Effect |
| --- | --- |
| `?fen=<FEN>` | Start from a position. Capture history is not reconstructed, so the move list starts empty. |
| `?difficulty=` | `casual`, `club`, `master`, or `human` (the two-player mode) |
| `?flip=1` | Start with Black at the bottom |
| `?lang=` | `en` or `it` (remembered) |
| `?probe=1` | Log a canvas pixel census after each paint |

**Desktop command line**

| Option | Effect |
| --- | --- |
| `--fen "FEN"` | Start from a position. Capture history is not reconstructed, so the move list starts empty. |
| `--difficulty` | Computer strength: `casual`, `club`, or `master` |
| `--mode` | Opponent: `ai` or `human` |
| `--language` | Interface language: `en` or `it` (English is the default) |
| `--flip` | Start with Black at the bottom |
| `--mute` | Start with move cues and music silent |
| `--debug`, `--trace`, `--log-file PATH`, `--no-log`, `--quiet` | Logging controls |

## Controls

**3D web build**

| Action | Input |
| --- | --- |
| Select a piece | Click or tap it |
| Move | Drag the piece to a destination, or click the piece and then the destination |
| Deselect | `Esc`, click the piece again, or click an empty square |
| Orbit the board | Drag empty board space |
| Zoom | Mouse wheel or pinch |
| Reset the camera | **Reset view** or `R` |
| Flip sides | **Flip** or `F` |
| New game | **New game** or `N` |
| Undo | **Undo** or `U` |
| Language | Language selector or `L` |
| Opponent | **Casual / Club / Master / 2P** segments |
| Sound cues | **Sound** chip |
| Music on/off | **Music** chip |
| Choose Off / Jazz / Classical / Ivory Avenue | **Now playing** → Music sheet |
| Next recording | **Next** in the Music sheet |
| Music volume | Slider in the Music sheet |
| Close the Music sheet | **Done**, `Esc`, or click the dimmed area |
| Haptics | **Haptics** chip, where supported |

**GTK 4 desktop build**

| Action | Input |
| --- | --- |
| Select / move | Left click |
| Deselect | `Esc`, or click the piece again |
| New game | **New game** button or `N` |
| Undo | **Undo** button or `U` (works while the engine thinks) |
| Flip board | **Flip** button or `F` |
| Language | **EN/IT** chip in the sidebar or `L` |
| Strength | **Casual / Club / Master** segments |
| Two-player | **2P** segment |
| Music mute/unmute | **Music** chip |
| Choose Off / Jazz / Classical / Ivory Avenue | **Now playing** strip → Music dialog |
| Next recording | **Next** in the Music dialog |
| Music volume | Slider in the Music dialog |
| Move cues on/off | Speaker chip or `M` |

## Under the Hood

```text
3D web build                                  GTK 4 desktop build
web/index.html + web/style.css                chess_app/app.py
  └─ web/js/app.js                              ├─ controller.py
       ├─ chess.js · ai.js · worker.js          │    ├─ chesslib.py
       ├─ scene3d.js (Three.js + GLB)           │    └─ ai.py
       ├─ audio.js + /api/music                 ├─ ui.py · ui_sidebar.py
       └─ i18n.js                               │    └─ art.py · cairo_backend.py
server.py (stdlib HTTP, loopback)               ├─ i18n.py · preferences.py
                                                 └─ sound.py · music_library.py
```

| Layer | 3D web build | GTK 4 desktop build |
| --- | --- | --- |
| Shell | `web/index.html`, `web/style.css`, `server.py` | `chess_app/app.py` |
| Board and painting | `web/js/scene3d.js` — Three.js scene, sculpted GLB pieces, lights, shadows, orbit/zoom | `chess_app/ui.py`, `ui_sidebar.py`, `art.py`, `cairo_backend.py` — vector art and Cairo canvas |
| Rules | `web/js/chess.js` | `chess_app/chesslib.py` |
| Engine | `web/js/ai.js` and `web/js/worker.js` | `chess_app/ai.py` on a worker thread |
| Language | `web/js/i18n.js` and browser storage | `chess_app/i18n.py` and `preferences.py` |
| Sound and music | `web/js/audio.js`, `web/assets/music/`, `/api/music` | `chess_app/sound.py`, `chess_app/music_library.py`; shared `web/assets/music/` |
| Tests | `tests_web/`, `scripts/run_web_tests.sh` | `tests/`, `scripts/run_tests.sh` |

The browser build has no framework beyond vendored Three.js and plain ES modules. The desktop build has no framework beyond the GTK stack and no third-party Python packages. Both rules implementations are held to the same perft reference positions, and both read the same recorded-music folder.

## Good to Know

- **Local by design.** The web server binds loopback only, has no bind-address option, and makes no outbound requests. The page loads its Three.js modules, GLB set, styles, and audio from that same local server. There are no accounts, analytics, or cloud services.
- **WebGL 2 is required for the 3D view.** The browser build renders through WebGL 2 and does not fall back to the Cairo desktop renderer. Use the GTK 4 build on a machine without WebGL.
- **Audio is optional.** Browser music uses the Web Audio API for Ivory Avenue and HTML audio for the recordings, and the first pointer or key gesture unlocks playback. The desktop prefers GStreamer, then falls back to available command-line players. If no backend exists, the game stays silent and the debug log records why.
- **State stays on the machine.** The browser remembers language, music mode, and volume in `localStorage`. The desktop keeps preferences, rotating logs, and generated cue WAVs in the user's local state directory; use `--no-log`, `--quiet`, `--log-file PATH`, or `CHESS_LOG=info` to change logging.
- **FEN positions are positions, not games.** Loading a FEN starts from that board and side to move; it does not invent capture history or move-list entries. The material count still describes the imbalance.
- **Where the images come from.** Every screenshot and the demo were captured from the 3D web build running locally at 1440×900; the controls still has the Music sheet scrim lightened so the sidebar language selector stays readable. The `preview/` and `tools/` folders are local-only, git-ignored helpers.
- **Desktop checks.** The GTK 4 build has been verified on X11 with GTK 4.18.6, PyGObject 3.50, and pycairo 1.27; Wayland, fractional HiDPI scaling, and touch input have not been exercised.
- **Music credits.** The recordings are part of the repository and the installed package; metadata and performer credits live in [`web/assets/music/CREDITS.txt`](web/assets/music/CREDITS.txt), and both builds link to that file from their music controls.

## License

MIT.

<p align="center"><em>Chess — Obsidian &amp; Ivory · local chess, at every angle.</em></p>
