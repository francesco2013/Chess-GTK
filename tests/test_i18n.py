"""Language switch: English default, Italian UI strings, remembered choice."""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from chess_app.controller import Game  # noqa: E402
from chess_app.i18n import (  # noqa: E402
    DEFAULT_LANGUAGE, LANGUAGES, TRANSLATIONS, normalise_language,
    save_language, stored_language, tr,
)
from chess_app.sound import Music  # noqa: E402
from chess_app.ui_sidebar import no_moves_note  # noqa: E402
from chess_app.chesslib import State, sq_index  # noqa: E402

fails = []


def check(name, cond, detail=""):
    print(("OK   " if cond else "FAIL ") + name + (f"  {detail}" if detail else ""))
    if not cond:
        fails.append(name)


# --- catalogue ------------------------------------------------------------- #
check("English is the default language", DEFAULT_LANGUAGE == "en")
check("English and Italian are offered", [k for k, _ in LANGUAGES] == ["en", "it"])
check("English is complete", set(TRANSLATIONS["en"]) == set(TRANSLATIONS["it"]))
check("unknown keys fall back to their key", tr("en", "no.such.key") == "no.such.key")
check("missing interpolation leaves no braces",
      tr("it", "status.to_move", color="Bianco") == "Muove il Bianco")
check("unknown locale falls back to English",
      normalise_language("fr") == "en" and normalise_language("it-IT") == "it")

# --- controller strings ---------------------------------------------------- #
g = Game(language="it")
check("Italian opens on Italian status", g.view.status == "Muove il Bianco", g.view.status)
check("Italian move subtitle", g.view.subtitle == "Mossa 1", g.view.subtitle)
check("view records the language", g.view.language == "it")
check("difficulty stays functional", g.difficulty == "club")
g.set_language("en")
check("switching back restores English", g.view.status == "White to move", g.view.status)
g.set_language("it")
g.click_square(sq_index("e2"))
check("legal-move selection has no hint", g.view.hint == "")
g.click_square(sq_index("e2"))
g.click_square(sq_index("a1"))
check("Italian blocked-piece hint", "nessuna mossa legale" in g.view.hint, g.view.hint)
check("Italian hint names the piece", "torre" in g.view.hint, g.view.hint)

g2 = Game(language="it")
g2.load_fen("4r1k1/8/8/8/8/8/8/1N2K3 w - - 0 1")
check("Italian check status", g2.view.status == "Bianco è sotto scacco", g2.view.status)
g2.click_square(sq_index("b1"))
check("Italian check hint", "sotto scacco" in g2.view.hint, g2.view.hint)

g3 = Game(language="it")
g3.load_fen("r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 4")
check("Italian checkmate status", g3.view.status == "Scacco matto — vince il Bianco",
      g3.view.status)
check("Italian result card", g3.view.result_headline == "Scacco matto",
      g3.view.result_headline)
check("Italian win detail", "Vince il Bianco" in g3.view.result_detail,
      g3.view.result_detail)

g4 = Game(language="it")
g4.load_fen("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1")
check("Italian draw reason is translated", "stallo" in g4.view.status, g4.view.status)
check("Italian empty move caption", no_moves_note(g4) == "Nessuna mossa giocata.",
      no_moves_note(g4))

g5 = Game(language="it")
g5.load_fen("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1")
check("Italian turn caption for an empty list",
      no_moves_note(g5) == "Ancora nessuna mossa — inizia il nero.", no_moves_note(g5))

# --- a chosen language is remembered -------------------------------------- #
tmp = tempfile.mkdtemp(prefix="chess-i18n-test-")
try:
    check("fresh store defaults to English", stored_language(tmp) == "en")
    save_language("it", tmp)
    check("language is persisted", stored_language(tmp) == "it")
    check("only the language key was needed",
          json.loads((Path(tmp) / "settings.json").read_text())["language"] == "it")
    save_language("it-IT", tmp)
    check("language codes are normalised before saving",
          json.loads((Path(tmp) / "settings.json").read_text())["language"] == "it")
    path = Path(tmp) / "settings.json"
    data = json.loads(path.read_text())
    data["sound"] = False
    path.write_text(json.dumps(data))
    save_language("en", tmp)
    merged = json.loads(path.read_text())
    check("saving the language does not clobber other settings",
          merged.get("sound") is False and merged.get("language") == "en", str(merged))

    # An explicit Italian Music instance translates its now-playing fallbacks.
    sound = Music.__new__(Music)
    sound.state_dir = tmp
    sound.mode = "ivory"
    sound.language = "it"
    check("music byline follows the language",
          sound.now_playing() == ("Ivory Avenue", "Sintetizzata nell'app"),
          str(sound.now_playing()))
    sound.mode = "off"
    check("music-off label follows the language",
          sound.now_playing()[0] == "Musica spenta", str(sound.now_playing()))
    sound.mode = "classical"
    sound._current = None
    check("missing-genre label follows the language",
          sound.now_playing()[0] == "Nessun brano classico trovato",
          str(sound.now_playing()))
finally:
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)

print("\nFAILURES:", len(fails))
sys.exit(1 if fails else 0)
