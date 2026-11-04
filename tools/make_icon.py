"""Render the app icon (512px) with the same vector pipeline as the board."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from chess_app.art import RR, E
from chess_app.canvas import PillowCanvas
from chess_app.ui import draw_piece


def make_icon(path="assets/icon.png", size=512):
    cv = PillowCanvas(size, size, scale=1, background="#00000000")
    cv.grad_box = (0, 0, size, size)
    pad = size * 0.045
    cv.fill(RR(pad, pad, size - 2 * pad, size - 2 * pad, size * 0.20),
            ("lin", (0.1, 0.0), (0.6, 1.0),
             [(0.0, "#3A281D", 1.0), (0.5, "#221812", 1.0), (1.0, "#0B0806", 1.0)]))
    cv.stroke(RR(pad + 2, pad + 2, size - 2 * pad - 4, size - 2 * pad - 4, size * 0.195),
              "#C9A227", 2.5, alpha=0.55)
    cv.grad_box = (0, 0, size, size)
    cv.fill([("M", pad, pad), ("L", size - pad, pad), ("L", size - pad, size - pad),
             ("L", pad, size - pad), ("Z",)],
            ("rad", (0.34, 0.24), 0.85,
             [(0.0, "#E8C070", 0.16), (0.6, "#E8C070", 0.04), (1.0, "#E8C070", 0.0)],
             (0.34, 0.24)))
    ps = size * 0.66
    draw_piece(cv, "N", (size - ps) / 2, size * 0.19, ps, shadow=True)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    cv.save(path)
    print("wrote", path)


if __name__ == "__main__":
    make_icon()
