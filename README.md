# Chess — Christmas Edition

A hand-painted chess desktop app for Linux: **GTK4 + Cairo**, pure Python, no
image assets, no web views. Every pixel of the board, the pieces and the
interface is drawn programmatically, so it stays razor sharp at any scale.

This build opens in the **Christmas Edition**: snowman pawns, present-wrapped
rooks, reindeer knights, Christmas-tree bishops, haloed angel queens and a
Santa king, on a frost-and-holly board with a wreath, warm fairy lights, falling
snow and a snowy midnight background. The original obsidian-and-walnut set is
still included as the **Classic** theme — see [Themes](#themes).

![Opening position](preview/start.png)

## Highlights

- **Christmas Edition, on by default.** All six piece types in both colours get
  hand-drawn festive costumes (the pawns become scarf-wearing snowmen), and the
  board gets frosted light squares, holly-green dark squares, a fir wreath,
  striped fairy lights and gently falling snow. The browser build adds a full 3D
  winter scene: snowy pines, wrapped presents, a snowman, warm lights and
  drifting snow.
- **Sculpted pieces in two costumes.** Ivory and obsidian Staunton sets built
  from bezier paths, shaded with a top-light gradient, a specular glint, a core
  shadow and a contact shadow that widens and fades as a piece is lifted.
- **Warm walnut board** (Classic) under one directional light, gold-hairline
  frame, brass corner pins, bevel highlights and in-frame coordinates.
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
- **Happy jazz soundtrack.** Both builds loop **"Ivory Avenue"**, an original
  32-bar AABA swing tune in C major: swung piano comping, a walking bass, ride
  cymbal and hi-hat pedal, and a vibraphone lead. It is synthesised at runtime
  (no audio files), loops forever, and has its own Music toggle — see
  [Sound](#sound).

## Themes

| Theme | How to choose it |
|---|---|
| **Christmas** (default) | The tree-shaped chip in the sidebar, the **Christmas / Classic** chip in the web panel, or `T` |
| **Classic** | The same chips or `T`; `--theme classic` at desktop launch; `?theme=classic` in the browser |

The desktop always opens in Christmas; the web build remembers the last choice
in `localStorage`, and `?theme=christmas` or `?theme=classic` overrides it for
that visit. The artwork for the desktop theme lives in `chess_app/christmas.py`
and its palette in `chess_app/themes.py`; the browser scene lives in
`web/js/christmas3d.js`.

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
sudo apt install ./dist/chess-obsidian-ivory_1.6.0_all.deb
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
                     [--mode ai|human] [--flip] [--theme christmas|classic]
                     [--version]
```

`--theme` chooses the default look for this launch: `christmas` (the default)
or `classic`. The theme also switches live from the sidebar tree chip or the
`T` key, so `--theme classic` is only needed when you want to start in the
original set.

`--fen` starts from any position, which is handy for reviewing endgames or
reproducing a bug. Capture history is not reconstructed for a loaded position —
a composed endgame would otherwise claim pieces were taken that never existed —
so the player rows stay empty and the material number describes the imbalance.

## Browser build

The same game also runs in a browser, with the same rules engine, the same
engine strengths, the same move list, eval bar, animation and promotion picker.
It opens in the Christmas Edition too, with a full 3D winter scene around the
board; the Classic theme restores the original studio scene.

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
| Audio | synthesised WAVs (cues + soundtrack) | `web/js/audio.js` (Web Audio, same cues and tune) |
| Shell | GTK 4 window | `index.html` + `server.py` |

The piece models are generated from a lathe/silhouette script,
`tools/build_pieces.py`, which needs Blender (headless) and writes
`web/assets/pieces.glb`. Re-run it after changing the profiles:
`blender --background --python tools/build_pieces.py`.

Both rules engines are held to one standard: the same six perft reference
positions must produce identical node counts, in Python and in JavaScript.

### Testing the web build

```bash
./scripts/run_web_tests.sh          # perft (depth 3), engine tactics, soundtrack, browser end-to-end
./scripts/run_web_tests.sh 4        # deeper perft
```

The end-to-end suite drives a real headless Chromium over the DevTools protocol
with trusted mouse events — selecting pieces, playing moves, waiting for the
engine's reply, undoing, flipping, promoting, and asserting the check, mate and
stalemate states — then checks that a HiDPI viewport still lays out and that no
console errors were raised. `?probe=1` prints a pixel census so a headless run
can prove the canvas was actually painted. A separate Node suite checks the
soundtrack's 32-bar form, chord voicings, swing grid, walking bass and
Web Audio scheduling.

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
| `?moves=e2e4,e7e5` | replay moves on load |
| `?theme=christmas\|classic` | choose the opening theme (overrides the saved choice) |
| `?probe=1` | log a pixel census after each paint |

## Sound

Both builds make their own sound; no audio files are shipped or downloaded.

### Soundtrack

The game loops **"Ivory Avenue"**, an original 32-bar AABA swing tune in C
major at 120 bpm. A piano comps rootless jazz voicings, an upright-style
bass walks through every root with a chromatic approach, a ride cymbal and
hi-hat pedal keep the swing, and a vibraphone plays the head (its bridge visits
F#dim7). The 64-second form repeats forever. The Music chip toggles it
independently of the move cues, and `--mute` starts both silent.

- **Desktop** — synthesises the tune once into
  `~/.local/state/chess-obsidian-ivory/sounds/music-jazz.wav` (22.05 kHz mono)
  in a background thread, then loops it through the installed player. Ringing
  notes are folded into the next pass so the loop join is exact; only the
  file's outer edges fade. The filename is versioned, so an older cached
  ambient track is never replayed. The choice is remembered in `settings.json`
  as `music`.
- **Browser** — schedules the same arrangement bar by bar with the Web Audio
  API, so it starts on the first tap or click. It lives on its own gain node;
  the Music chip and the move-cue chip never interfere.

### Move cues

- **Desktop** — cues are synthesised once into 44.1 kHz mono WAVs under the
  same `sounds/` directory and handed to whichever player is installed
  (`paplay`, `pw-play`, `aplay`, `ffplay` or `play`). Each cue plays in a
  short-lived subprocess, so a move never waits for audio. If no player is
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
| Theme | Tree-shaped chip in the sidebar, or `T` |
| Strength | **Casual / Club / Master** segments |
| Two-player | **2P** segment |

## Layout

```
chess_app/
  chesslib.py      rules: movegen, legal moves, SAN, results, perft
  ai.py            alpha-beta search, evaluation, difficulty levels
  controller.py    game state machine — no GTK, fully unit-testable
  art.py           piece geometry (bezier paths) + ivory/obsidian palettes
  christmas.py     desktop Christmas artwork: costumes, wreath, lights, snow
  themes.py        Classic / Christmas palettes and the live theme switch
  canvas.py        backend-neutral Canvas + Pillow backend (offline renders)
  cairo_backend.py Cairo backend + PaintCache (layouts/sprites/surfaces)
  ui.py            layout, board layers (static / overlays / pieces)
  ui_sidebar.py    sidebar (static chrome / dynamic content), promotion modal
  app.py           GTK4 shell: window, input, animation, pulse, threading, CLI
tests/
  test_perft.py       perft node counts (engine correctness)
  test_ai.py          tactics, legality, latency, self-play
  test_controller.py  selection, undo, promotion, 2P, mate/stalemate, castling
  test_app_smoke.py   GTK input logic driven through a stubbed `gi`
scripts/
  run.sh              launch the desktop app
  build_deb.sh        build dist/chess-obsidian-ivory_<ver>_all.deb
  run_web.sh          serve the browser build on loopback
  run_tests.sh        desktop suites
  run_web_tests.sh    rules, engine and browser suites
web/
  index.html, style.css
  js/                 chess.js, ai.js, app.js, worker.js, audio.js, scene3d.js,
                      christmas3d.js
  js/vendor/          three.js + GLTFLoader + RoomEnvironment (vendored)
  assets/pieces.glb   generated by tools/build_pieces.py (Blender)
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
./scripts/run_tests.sh                 # all four suites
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
