# Chess — Obsidian & Ivory

A hand-painted chess desktop app for Linux: **GTK4 + Cairo**, pure Python, no
image assets, no web views. Every pixel of the board, the pieces and the
interface is drawn programmatically, so it stays razor sharp at any scale.

![Opening position](preview/start.png)

## Highlights

- **Sculpted 3D pieces.** Ivory and obsidian Staunton sets built from bezier
  paths, shaded with a top-light gradient, a specular glint, a core shadow and a
  contact shadow that widens and fades as a piece is lifted.
- **Warm walnut board** under one directional light, gold-hairline frame, brass
  corner pins, bevel highlights and in-frame coordinates.
- **Complete chess rules.** Legal move generation (castling, en passant,
  promotion, check/checkmate/stalemate), draw detection (50-move, threefold,
  insufficient material), SAN notation — verified against the standard *perft*
  node counts, including Kiwipete (97,862 nodes at depth 3).
- **Built-in engine.** Iterative-deepening alpha-beta with piece-square tables,
  MVV-LVA ordering and quiescence search. Three strengths plus two-player mode.
  Runs on a worker thread; results return through the main loop.
- **Considered interaction.** Move animation with a lifting arc (king *and* rook
  on castling), legal-move beads, capture rings, last-move wash, a breathing
  check halo, promotion picker, undo that never strands the engine, cursor
  feedback, and keyboard shortcuts.
- **Recorded jazz and classical, plus Ivory Avenue.** A Music chooser offers
  Off, Jazz, Classical and the original synthesised Ivory Avenue, with shuffle,
  Next, an independent remembered volume and visible track credits. Both builds
  share one folder of ten Ogg recordings under `web/assets/music`.
- **English or Italian interface.** English stays the default. The language
  chip in the desktop sidebar (or `L`) and the Language menu in the browser
  switch every caption, hint and result; the choice is remembered. `--language
  it` and `?lang=it` start either build in Italian.

## Performance

A chess board repaints on every animation frame, so the painting path is built
around three caches in `cairo_backend.PaintCache`:

| Cache | Key | Why |
|---|---|---|
| `layouts` | (text, size, weight, family) | a Pango layout is expensive to build, trivial to reuse |
| `sprites` | (piece, size, scale) | each piece rasterises once into an ARGB32 surface, then blits |
| `surfaces` | (window size, orientation) | backdrop + board wood + coordinates + panel chrome rasterise once per size |

Measured with `tools/bench_paint.py` on a 1240x860 window with 32 pieces
(Cairo ImageSurface, i.e. the real backend):

| Frame | Before | After | |
|---|---|---|---|
| opening (static) | 46.0 ms | **2.2 ms** | 21 fps → 450 fps |
| midgame + selection | 45.3 ms | **2.4 ms** | 22 fps → 413 fps |
| midgame + animation | 44.4 ms | **2.8 ms** | 22 fps → 353 fps |

That is **~19x faster** and roughly 15% of a 60 fps budget, so animation and the
check pulse are smooth even on modest hardware. Cache keys include the device
scale, so HiDPI stays crisp; all caches are bounded and cleared on close.

## Install on Ubuntu (easiest)

**Option 1 — the .deb** (double-click, or one command):

```bash
sudo apt install ./dist/chess-obsidian-ivory_1.7.0_all.deb
```

> Use **`apt`**, not `dpkg -i`: plain dpkg does not install dependencies and
> will leave the package half-configured. If that already happened, repair it
> with `sudo apt-get -f install`.

Then launch **Chess — Obsidian & Ivory** from the applications menu, or type
`chess-obsidian-ivory`. Remove it with `sudo apt remove chess-obsidian-ivory`.

**Option 2 — run it straight from the source tree** (nothing to install):

```bash
cd chess-gtk && /usr/bin/python3 -m chess_app.main
```

That is the exact command the packaged launcher runs, so both routes show the
identical app; running from source only skips the menu entry and the `PATH`
launcher the `.deb` installs. The tree needs the GTK packages listed below.

### Requirements

- Ubuntu 22.04+ / Debian 12+ (GTK 4.6+; tested on GTK 4.18)
- Python 3.10+ with `python3-gi`, `python3-gi-cairo`, `gir1.2-gtk-4.0`
  (the .deb installs these for you)
- GStreamer introspection and plugins for recorded jazz/classical:
  `gir1.2-gstreamer-1.0`, `gstreamer1.0-plugins-base`,
  `gstreamer1.0-plugins-good` (the .deb depends on these). `gst-play-1.0` or
  `ffplay` can take over when the GStreamer bindings are absent.

### Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `dpkg: dependency problems prevent configuration` | `dpkg -i` does not resolve dependencies | `sudo apt-get -f install` (or reinstall with `sudo apt install ./file.deb`) |
| Window opens blank, log says `Couldn't find foreign struct converter for 'cairo.Context'` | PyGObject's cairo bridge is missing | `sudo apt install python3-gi-cairo` — the app now detects this and tells you |
| `chess-obsidian-ivory: command not found` | `~/.local/bin` not on `PATH` | `export PATH="$HOME/.local/bin:$PATH"` |
| Menu entry missing after a per-user install | desktop database not refreshed | `update-desktop-database ~/.local/share/applications` |

### Command line

```
chess-obsidian-ivory [--fen FEN] [--difficulty casual|club|master]
                     [--mode ai|human] [--language en|it] [--flip] [--version]
```

`--fen` starts from any position, which is handy for reviewing endgames or
reproducing a bug. Capture history is not reconstructed for a loaded position —
a composed endgame would otherwise claim pieces were taken that never existed —
so the player rows stay empty and the material number describes the imbalance.
`--language it` starts the interface in Italian; without the flag the last
choice made with the sidebar language chip is used, and English is the default.

## Browser build

The same game also runs in a browser, with the same rules engine, the same
engine strengths, the same move list, eval bar, animation and promotion picker.

```bash
./scripts/run_web.sh               # serves on http://127.0.0.1:8787 and opens a tab
./scripts/run_web.sh --port 9000
./scripts/run_web.sh --no-browser  # headless / scripted use

The server binds **127.0.0.1 only** and makes no outbound connections: there is
no `--bind` option, so the game is never exposed to the network.
```

Installed from the .deb, the same thing is `chess-obsidian-ivory-web` (also in
the applications menu as **Chess — Obsidian & Ivory (Web)**). Launching it again
reopens the tab on the server that is already running instead of starting a
second one.

There is no framework to install: `server.py` is a standard-library HTTP server
and the client is plain ES modules. Nothing is fetched from the network, so the
app works fully offline.

### How the two builds relate

The browser build is **3D**: the board is a real-time Three.js scene with
sculpted pieces, studio lighting, soft shadows and reflections, instead of the
desktop build's hand-painted Cairo artwork. The rules engine, AI, sound and
game flow are still the shared, tested code — only the presentation layer
diverged.

| Layer | Desktop | Browser |
|---|---|---|
| Rules / engine | `chess_app/chesslib.py`, `ai.py` | `web/js/chess.js`, `ai.js` (port) |
| Scene / artwork | `ui.py`, `art.py` (Cairo) | `web/js/scene3d.js` + `web/assets/pieces.glb` (Three.js) |
| Audio | synthesised cues and Ivory Avenue; GStreamer/ffplay for the shared recordings | `web/js/audio.js` (Web Audio cues and Ivory Avenue; HTML audio for the shared recordings) |
| Shell | GTK 4 window | `index.html` + `server.py` |

The piece models are generated from a lathe/silhouette script,
`tools/build_pieces.py`, which needs Blender (headless) and writes
`web/assets/pieces.glb`. Re-run it after changing the profiles:
`blender --background --python tools/build_pieces.py`.

Both rules engines are held to one standard: the same six perft reference
positions must produce identical node counts, in Python and in JavaScript.

### Testing the web build

```bash
./scripts/run_web_tests.sh          # perft (depth 3), engine tactics, music/server, browser end-to-end
./scripts/run_web_tests.sh 4        # deeper perft
```

The end-to-end suite drives a real headless Chromium over the DevTools protocol
with trusted mouse events — selecting pieces, playing moves, waiting for the
engine's reply, undoing, flipping, promoting, and asserting the check, mate and
stalemate states — then checks that a HiDPI viewport still lays out and that no
console errors were raised. `?probe=1` prints a pixel census so a headless run
can prove the canvas was actually painted. The music suite checks the shared
library scan, choice switching, persistence, the first-gesture rule, relative
media URLs, and the server's `audio/ogg` MIME type and byte-range responses.

### Phones and tablets

The 3D scene fills the viewport and the control panel docks beside it on wide
screens; below 900 px the panel stacks underneath the board. Controls adapt to
the pointer:

- **Drag & drop** moves your pieces (a piece lifts, follows the pointer and
  snaps back on an illegal target); **tap** selects and shows the legal-move
  markers.
- **Orbit** with left-drag on empty board space or the right button, **zoom**
  with the wheel or a pinch, **reset view** with the View button or `R`.
- Touch has no hover state, and `viewport-fit=cover` plus
  `env(safe-area-inset-*)` keep the scene clear of notches; rotation triggers a
  relayout through a ResizeObserver.

### Dev URLs

| Query | Effect |
|---|---|
| `?fen=<FEN>` | start from a position |
| `?difficulty=casual\|club\|master\|human` | strength, or two-player |
| `?flip=1` | black at the bottom |
| `?lang=en\|it` | interface language (remembered) |
| `?moves=e2e4,e7e5` | replay moves on load |
| `?probe=1` | log a pixel census after each paint |

## Sound

Move cues, the Ivory Avenue tune and the recorded jazz/classical library are
three separate audio layers. The recordings are part of the repository and
the installed `.deb`; nothing is downloaded at runtime.

### Music

The **Now playing** strip (under the wordmark on desktop, under the controls in
the browser) opens the Music dialog. It offers **Off**, **Jazz**, **Classical**
and **Ivory Avenue**; the Music chip remains a quick mute/unmute. The choice
and its 0–100 volume are independent of the move cues and remembered between
runs. On first use a fresh store selects Ivory Avenue, and an old on/off
`music` setting is migrated (off → Off, on → Ivory Avenue).

Jazz and Classical scan `web/assets/music/jazz` and
`web/assets/music/classical` (sorted, only `.ogg`, `.oga`, `.mp3` and `.flac`),
shuffle each pass without letting the first track repeat the last one, advance
automatically at end of track, and expose a **Next** button. The current
title, composer and performer come from
[`web/assets/music/CREDITS.txt`](web/assets/music/CREDITS.txt); the dialog's
**Music credits** entry opens that file on both builds. Dropping a new audio
file into either genre folder needs no code change — it is picked up the next
time the desktop app starts or the browser page loads.

- **Desktop** — Ivory Avenue is still synthesised once into
  `~/.local/state/chess-obsidian-ivory/sounds/music-jazz.wav` (22.05 kHz
  mono) in the background. Both that file and the recordings are played by a
  background worker with end-of-track detection, stop and volume: GStreamer
  via `gi` is preferred, then `gst-play-1.0`, then `ffplay`. On GStreamer the
  volume changes live; a missing backend leaves music silent and logs a line
  rather than failing. `music_choice`, `music_volume` (and the legacy `music`
  flag) live in `settings.json` alongside the cue preference.
- **Browser** — cues and Ivory Avenue use the Web Audio API; jazz and classical
  use one `HTMLAudioElement` at a time, loaded from relative URLs. The
  `server.py` endpoint `api/music` is generated by scanning the two folders
  and carries the credits metadata; audio files are served with matching MIME
  types and byte-range support. Nothing sounds before the first click, tap or
  key press, and a saved on-mode starts on that gesture.

`--mute` starts both the move cues and the music silent on the desktop. The
`M` key toggles the cues, not the music.

### Language

English is the default for both builds. The desktop sidebar has an `EN`/`IT`
language chip next to the sound and music chips (or press `L`); the browser has
a Language menu under the toggles. Switching language immediately relabels the
sidebar, buttons, hints, status, result card, promotion prompt, music dialog
and available move notes. The browser remembers the choice in localStorage
(`chess.language`), the desktop in `settings.json` (`language`). The
`--language en|it` flag and `?lang=en|it` query parameter override the stored
choice for that launch.

### Move cues

- **Desktop** — cues are synthesised once into 44.1 kHz mono WAVs under
  `~/.local/state/chess-obsidian-ivory/sounds/` and handed to whichever player
  is installed (`paplay`, `pw-play`, `aplay`, `ffplay` or `play`). Playback runs
  in a short-lived subprocess, so a move never waits for audio. If no player is
  found the game runs silently and the debug log says so — sound is never a
  hard dependency. Toggle with the speaker chip in the sidebar or the `M` key;
  the choice is remembered in `settings.json` as `sound`.
- **Browser** — the same cues are synthesised live with the Web Audio API, so
  they start on the first tap or click (browsers require a gesture). Toggle
  with the speaker chip.

| Cue | When |
|---|---|
| move / capture / castle | a piece is set down, taken, or the king castles |
| check | the move gives check (takes precedence over capture) |
| promote | a pawn is promoted |
| win / draw | checkmate, or any drawn result |
| select / reject / undo | picking a piece up, a move that cannot be played, undo |

## Touch feedback

On phones and tablets a tap gets a response even before the move resolves:

- the touched square **flashes** for 150 ms (this is the feedback that always
  works — iOS Safari has no Vibration API);
- **haptics** on Android, with patterns per event: a short tick for selecting, a
  firmer buzz for a capture, a triple pulse for check, longer for a win;
- buttons show a pressed state, and the vibrate chip hides itself on platforms
  that cannot vibrate.

## Debug logging

Verbose logging is **on by default** — every click, key press, move, engine
search and error goes to:

```
~/.local/state/chess-obsidian-ivory/debug.log
```

The file opens with a banner (OS, Python, GTK/Pango/cairo versions, display
backend, renderer, DPI, fonts, argv) so a single file is enough to diagnose a
problem. Rotates at 4 MB, one backup (`debug.log.1`).

```bash
chess-obsidian-ivory                 # normal: DEBUG to file + stderr
chess-obsidian-ivory --trace         # + mouse motion and per-frame draws
chess-obsidian-ivory --log-file ~/chess.log
chess-obsidian-ivory --no-log        # file off, console only
chess-obsidian-ivory --quiet         # file only, no console
CHESS_LOG=info chess-obsidian-ivory  # level via environment
```

Sample lines:

```
INFO  controller.play:167   move 1. e4   e2→e4
INFO  ai.choose_move:242    search level=club max_depth=3 reached=3 nodes=2195
                            aborted=False 297 ms → b8c6  «engine»
INFO  app._ai_done:518      engine: play b8c6 after 297 ms
DEBUG app._on_press:271     press  x=469 y=675 → button=None square=e2
WARNING app._on_draw:179    slow frame 37.2 ms (draw #13)
CRITICAL debug_log.hook:187 UNCAUGHT EXCEPTION in main thread + traceback
```

Uncaught exceptions (main thread *and* worker threads) are logged with full
tracebacks and GTK/GLib warnings are captured too, so nothing is silent.

## When you are in check

Being in check used to be invisible: every piece except the king is immobile,
so clicking around looks like the game has frozen. The sidebar now states it
outright —

> **White is in check**
> 3 legal replies — the king must move

— and clicking a piece that cannot answer the check replaces the subtitle with a
plain-language reason (*"The pawn can't help — you're in check."*) for a few
seconds. The checked king's square also pulses red.

## Performance under load

The engine runs on a worker thread in the same process, so it competes for the
GIL. Two measures keep the window responsive:

- the search hands the GIL back every 64 nodes (`time.sleep(0)`), which cut the
  worst paint latency from 362 ms to 272 ms at no measurable cost to search speed;
- repaints that would only redraw a hover highlight are **deferred while the
  engine is thinking**, so no frame is painted during a search at all.

Measured with the local contention benchmark (1536x830, HiDPI scale 2):

| Situation | Frame cost |
|---|---|
| idle | 8.3 ms |
| engine searching, before | 378 ms |
| engine searching, after (yield + deferral) | 0 frames painted |

## Controls

| Action | Input |
|---|---|
| Select / move | left click |
| Deselect | `Esc`, or click the piece again |
| New game | **New game** button, or `N` |
| Undo | **Undo** button, or `U` (works even while the engine thinks) |
| Flip board | **Flip** button, or `F` |
| Language | sidebar **EN/IT** chip, or `L` (browser: **Language** menu) |
| Strength | **Casual / Club / Master** segments |
| Two-player | **2P** segment |
| Music on/off | **Music** chip |
| Choose Off / Jazz / Classical / Ivory Avenue | **Now playing** strip → Music dialog |
| Next recording | **Next** in the Music dialog |
| Music volume | slider in the Music dialog (independent of move cues) |

## Layout

```
chess_app/
  chesslib.py      rules: movegen, legal moves, SAN, results, perft
  ai.py            alpha-beta search, evaluation, difficulty levels
  controller.py    game state machine — no GTK, fully unit-testable
  i18n.py          English/Italian catalogue, language lookup and interpolation
  preferences.py   shared settings.json reader/writer
  art.py           piece geometry (bezier paths) + ivory/obsidian palettes
  canvas.py        backend-neutral Canvas + Pillow backend (offline renders)
  cairo_backend.py Cairo backend + PaintCache (layouts/sprites/surfaces)
  ui.py            layout, board layers (static / overlays / pieces)
  ui_sidebar.py    sidebar (static chrome / dynamic content), promotion modal
  app.py           GTK4 shell: window, input, animation, pulse, threading, CLI
  music_library.py recordings scan, credits, shuffle playlist, playback backends
tests/
  test_perft.py       perft node counts (engine correctness)
  test_ai.py          tactics, legality, latency, self-play
  test_controller.py  selection, undo, promotion, 2P, mate/stalemate, castling
  test_i18n.py        English/Italian strings, switching, persistence
  test_app_smoke.py   GTK input logic driven through a stubbed `gi`
  test_music.py       library scan, credits, shuffle, settings, playback worker
  test_sound.py       cue synthesis and the generated Ivory Avenue tune
scripts/
  run.sh              launch the desktop app
  build_deb.sh        build dist/chess-obsidian-ivory_<ver>_all.deb
  run_web.sh          serve the browser build on loopback
  run_tests.sh        desktop suites
  run_web_tests.sh    rules, engine, music/server and browser suites
web/
  index.html, style.css
  js/                 chess.js, ai.js, app.js, worker.js, audio.js, scene3d.js, i18n.js
  js/vendor/          three.js + GLTFLoader + RoomEnvironment (vendored)
  assets/pieces.glb   generated by tools/build_pieces.py (Blender)
  assets/music/       the shared jazz/classical Ogg library plus CREDITS.txt
```

Developer-only helpers (benchmarks, headless screenshot harnesses, the artwork
exporter, icon generation) are kept locally and are deliberately **not tracked**:
they are not needed to build or run either app.

The idea that makes this testable off-screen: **one drawing API, two backends**.
`paint_app()` is written once against `Canvas`; `CairoCanvas` is what GTK paints
with, `PillowCanvas` renders the identical scene to a PNG. Screenshots in the
local `preview/` folder are Pillow renders or real GTK windows captured under
Xvfb; like `tools/`, that folder is not tracked.

## Tests

```bash
./scripts/run_tests.sh                 # all desktop suites
python3 tests/test_perft.py 4          # deeper perft
```

## Verified on

- **GTK 4.18.6 / PyGObject 3.50 / pycairo 1.27**, Cairo renderer under Xvfb:
  window opens, clicks select and move, engine replies, animation, promotion
  modal, check pulse, resize. See `preview/live_*.png`.
- Perft to depth 4; app logic by the headless suites.
- Not yet exercised: Wayland, fractional HiDPI scaling, and touch input.

## License

MIT — do whatever you like.
