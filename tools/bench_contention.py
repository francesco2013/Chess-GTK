"""Frame cost under GIL contention + HiDPI, i.e. what the user actually gets."""
import os, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cairo
from chess_app.ai import choose_move
from chess_app.cairo_backend import CairoCanvas, PaintCache
from chess_app.chesslib import State, sq_index
from chess_app.ui import View
from chess_app.ui_sidebar import paint_app

W, H = 1536, 830          # the user's drawing area (logical), HiDPI scale 2


def make_view():
    v = View(state=State.from_fen("r1bqkbnr/pppp1ppp/2n5/4p3/4P3/2N5/PPPP1PPP/R1BQKBNR w KQkq - 2 3"))
    v.moves_san = ["e4", "e5", "Nc3", "Nc6"]
    return v


def run(scale, contend, n=30, label=""):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(W * scale), int(H * scale))
    surf.set_device_scale(scale, scale)
    cr = cairo.Context(surf)
    cache = PaintCache()
    view = make_view()
    paint_app(CairoCanvas(cr, W, H, cache=cache), W, H, view)

    stop = threading.Event()
    if contend:
        def search():
            st = State.from_fen("r1bqkbnr/pppp1ppp/2n5/4p3/4P3/2N5/PPPP1PPP/R1BQKBNR w KQkq - 2 3")
            while not stop.is_set():
                choose_move(st, "club")          # keeps the GIL busy like the real engine
        t = threading.Thread(target=search, daemon=True)
        t.start()
        time.sleep(0.15)

    times = []
    for _ in range(n):
        t0 = time.perf_counter()
        paint_app(CairoCanvas(cr, W, H, cache=cache), W, H, view)
        surf.flush()
        times.append((time.perf_counter() - t0) * 1000)
    stop.set()
    times.sort()
    print(f"{label:38s} median {times[len(times)//2]:6.1f} ms   max {times[-1]:6.1f} ms")
    return times[len(times) // 2]


if __name__ == "__main__":
    print(f"drawing area {W}x{H}")
    run(1.0, False, label="scale 1.0, UI alone")
    run(2.0, False, label="scale 2.0 (HiDPI), UI alone")
    run(1.0, True,  label="scale 1.0, engine searching")
    run(2.0, True,  label="scale 2.0, engine searching  <- user")
