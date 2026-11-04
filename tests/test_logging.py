"""Debug logging: banner, levels, errors, and app-side capture."""
import logging
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from chess_app import debug_log

fails = []


def check(name, cond, detail=""):
    print(("OK   " if cond else "FAIL ") + name + (f"  {detail}" if detail else ""))
    if not cond:
        fails.append(name)


def read(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except FileNotFoundError:
        return ""


tmp = tempfile.mkdtemp(prefix="chess-log-test-")

# --- parse_level ---------------------------------------------------------- #
check("parse_level trace", debug_log.parse_level("trace") == debug_log.TRACE)
check("parse_level debug default", debug_log.parse_level("nonsense") == logging.DEBUG)
check("parse_level int passthrough", debug_log.parse_level(20) == logging.INFO)

# --- default path honours XDG_STATE_HOME ---------------------------------- #
old_state = os.environ.get("XDG_STATE_HOME")
os.environ["XDG_STATE_HOME"] = tmp
p = debug_log.default_log_path()
check("log path under XDG_STATE_HOME", p.startswith(tmp) and p.endswith("debug.log"), p)
if old_state is None:
    del os.environ["XDG_STATE_HOME"]
else:
    os.environ["XDG_STATE_HOME"] = old_state

# --- setup writes a file, banner included --------------------------------- #
path = os.path.join(tmp, "debug.log")
debug_log.reset()
log = debug_log.setup(level="debug", path=path, console=False)
check("setup returns root logger", log is logging.getLogger())
check("log file created", os.path.exists(path))
check("log_file_path reports it", debug_log.log_file_path(log) == os.path.abspath(path))

body = debug_log.log_environment(log, argv=["chess", "--debug"], level=logging.DEBUG,
                                 log_file=path)
check("banner mentions versions", "gtk" in body.lower() and "python" in body.lower())
check("banner mentions app version", "app         :" in body)
check("gi-cairo status reported", "gi-cairo" in body)

logging.getLogger("chess.app").info("hello from the test")
text = read(path)
check("message written", "hello from the test" in text)
check("banner persisted to file", "debug session" in text)
check("thread name absent for main thread",
      "hello from the test  «" not in text)
check("log path written", path.split("/")[-1] in text)

# --- level filtering ------------------------------------------------------ #
debug_log.reset()
path2 = os.path.join(tmp, "info.log")
log = debug_log.setup(level="info", path=path2, console=False)
logging.getLogger("chess.app").debug("invisible debug line")
logging.getLogger("chess.app").info("visible info line")
text2 = read(path2)
check("debug suppressed at info level", "invisible debug line" not in text2)
check("info kept at info level", "visible info line" in text2)

# --- uncaught exception handler ------------------------------------------- #
try:
    raise RuntimeError("boom for the test")
except RuntimeError:
    sys.excepthook(*sys.exc_info())
text2 = read(path2)
check("uncaught exception logged", "UNCAUGHT EXCEPTION" in text2)
check("traceback captured", "RuntimeError: boom for the test" in text2)

# --- thread excepthook ---------------------------------------------------- #
import threading


def boom():
    raise ValueError("thread boom")


t = threading.Thread(target=boom, name="test-worker")
t.start()
t.join()
text2 = read(path2)
check("thread exception logged", "UNCAUGHT EXCEPTION in thread test-worker" in text2,
      "" if "thread test-worker" in text2 else text2[-200:])

# --- controller/engine instrumentation ------------------------------------ #
from chess_app.chesslib import sq_index
from chess_app.controller import Game

debug_log.reset()
path3 = os.path.join(tmp, "app.log")
debug_log.setup(level="debug", path=path3, console=False)
g = Game(difficulty="casual")
g.click_square(sq_index("e2"))
g.click_square(sq_index("e4"))
g.undo()
g.flip()
text3 = read(path3)
check("new game logged", "new game" in text3)
check("move logged with san", "move 1" in text3 and "e4" in text3)
check("selection logged", "select e2" in text3)
check("undo logged", "undo: removed 1 ply" in text3)
check("flip logged", "board flipped" in text3)

# --- engine logs depth/nodes ---------------------------------------------- #
from chess_app.ai import choose_move
from chess_app.chesslib import START_FEN, State

mv = choose_move(State.from_fen(START_FEN), "casual")
text3 = read(path3)
check("engine logged", "search level=casual" in text3)
check("engine reported depth", "reached=" in text3 and "nodes=" in text3)
check("engine logged a move", mv is not None and mv.uci() in text3)

# --- rotation configured -------------------------------------------------- #
handlers = [h for h in logging.getLogger().handlers if hasattr(h, "maxBytes")]
check("rotating handler configured",
      bool(handlers) and handlers[0].maxBytes == debug_log.MAX_BYTES,
      str([h.maxBytes for h in handlers]))

# --- no-log mode ---------------------------------------------------------- #
debug_log.reset()
log = debug_log.setup(level="debug", path=False, console=False)
check("--no-log writes no file", debug_log.log_file_path(log) is None)

debug_log.reset()
print("\nFAILURES:", len(fails))
sys.exit(1 if fails else 0)
