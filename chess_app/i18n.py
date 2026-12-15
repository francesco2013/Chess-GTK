"""Language support for the desktop build.

English is the default. Every user-facing string the desktop paints or puts
in the view model goes through :func:`tr`; missing keys fall back to English so
a partial translation never leaves a blank label.
"""
from __future__ import annotations

from .preferences import load_settings, save_setting

DEFAULT_LANGUAGE = "en"
LANGUAGE_SETTING = "language"
LANGUAGES = (
    ("en", "English"),
    ("it", "Italiano"),
)
LANGUAGE_KEYS = tuple(key for key, _label in LANGUAGES)
LANGUAGE_LABELS = dict(LANGUAGES)

ENGLISH = {
    "color.white": "White",
    "color.black": "Black",
    "status.to_move": "{color} to move",
    "status.in_check": "{color} is in check",
    "status.checkmate": "Checkmate — {color} wins",
    "status.draw": "Draw — {reason}",
    "result.checkmate": "Checkmate",
    "result.draw": "Draw",
    "result.win_detail.one": "{color} wins · {moves} moves",
    "result.win_detail.other": "{color} wins · {moves} moves",
    "result.draw_detail.one": "{reason} · {moves} moves",
    "result.draw_detail.other": "{reason} · {moves} moves",
    "subtitle.move": "Move {n}",
    "subtitle.check": " · check",
    "subtitle.moves.one": "1 move",
    "subtitle.moves.other": "{n} moves",
    "reason.checkmate": "checkmate",
    "reason.stalemate": "stalemate",
    "reason.fifty-move rule": "fifty-move rule",
    "reason.insufficient material": "insufficient material",
    "reason.threefold repetition": "threefold repetition",
    "hint.in_check": "The {piece} can't help — you're in check.",
    "hint.no_moves": "The {piece} has no legal moves.",
    "piece.pawn": "pawn",
    "piece.knight": "knight",
    "piece.bishop": "bishop",
    "piece.rook": "rook",
    "piece.queen": "queen",
    "piece.king": "king",
    "piece.unknown": "piece",
    "moves.none": "No moves yet",
    "moves.none_played": "No moves were played.",
    "moves.none_yet_start": "No moves yet — {color} to start.",
    "moves.heading": "MOVES",
    "difficulty.casual": "Casual",
    "difficulty.club": "Club",
    "difficulty.master": "Master",
    "difficulty.human": "2P",
    "difficulty.aria": "Opponent",
    "mode.two_players": "2 players",
    "turn.thinking": "Thinking",
    "turn.searching": "searching…",
    "turn.game_over": "Game over",
    "turn.check_advice_king": "the king must move",
    "turn.check_advice_any": "move the king, block, or capture",
    "turn.check_replies.one": "1 legal reply — {advice}",
    "turn.check_replies.other": "{n} legal replies — {advice}",
    "button.new": "New game",
    "button.undo": "Undo",
    "button.flip": "Flip",
    "button.reset_view": "Reset view",
    "button.reset_view_title": "Reset camera (R)",
    "keyhint.new": "New game",
    "keyhint.undo": "Undo",
    "keyhint.flip": "Flip board",
    "promo.title": "Promote to",
    "promo.aria": "Choose promotion",
    "board.aria": "3D chess board",
    "eval.title": "Engine evaluation",
    "footer.hint": "Drag a piece to move · drag the background to orbit · scroll to zoom",
    "chip.sound": "Sound",
    "chip.music": "Music",
    "chip.music_title": "Turn music on or off",
    "chip.haptics": "Haptics",
    "language.label": "Language",
    "language.aria": "Language",
    "music.heading": "Music",
    "music.settings": "Music settings",
    "music.now_playing": "Now playing",
    "music.choice_aria": "Music choice",
    "music.choose": "CHOOSE MUSIC",
    "music.next": "Next",
    "music.credits": "Music credits",
    "music.volume": "Volume",
    "music.done": "Done",
    "music.off": "Music off",
    "music.unavailable": "Music unavailable",
    "music.loading": "Loading music…",
    "music.loading_short": "Loading…",
    "music.no_tracks": "No {genre} tracks found",
    "music.no_tracks_genre": "No tracks in this genre",
    "music.library_error": "Music library unavailable",
    "music.library_error_byline": "Could not load the music library",
    "music.untitled": "Untitled",
    "music.fallback": "Music",
    "music.byline.synth": "Synthesised in the app",
    "music.mode.off": "Off",
    "music.mode.jazz": "Jazz",
    "music.mode.classical": "Classical",
    "music.mode.ivory": "Ivory Avenue",
}

ITALIAN = {
    "color.white": "Bianco",
    "color.black": "Nero",
    "status.to_move": "Muove il {color}",
    "status.in_check": "{color} è sotto scacco",
    "status.checkmate": "Scacco matto — vince il {color}",
    "status.draw": "Patta — {reason}",
    "result.checkmate": "Scacco matto",
    "result.draw": "Patta",
    "result.win_detail.one": "Vince il {color} · 1 mossa",
    "result.win_detail.other": "Vince il {color} · {moves} mosse",
    "result.draw_detail.one": "{reason} · 1 mossa",
    "result.draw_detail.other": "{reason} · {moves} mosse",
    "subtitle.move": "Mossa {n}",
    "subtitle.check": " · scacco",
    "subtitle.moves.one": "1 mossa",
    "subtitle.moves.other": "{n} mosse",
    "reason.checkmate": "scacco matto",
    "reason.stalemate": "stallo",
    "reason.fifty-move rule": "regola delle 50 mosse",
    "reason.insufficient material": "materiale insufficiente",
    "reason.threefold repetition": "triplice ripetizione",
    "hint.in_check": "{piece}: nessuna mossa legale — sei sotto scacco.",
    "hint.no_moves": "{piece}: nessuna mossa legale.",
    "piece.pawn": "pedone",
    "piece.knight": "cavallo",
    "piece.bishop": "alfiere",
    "piece.rook": "torre",
    "piece.queen": "donna",
    "piece.king": "re",
    "piece.unknown": "pezzo",
    "moves.none": "Ancora nessuna mossa",
    "moves.none_played": "Nessuna mossa giocata.",
    "moves.none_yet_start": "Ancora nessuna mossa — inizia il {color}.",
    "moves.heading": "MOSSE",
    "difficulty.casual": "Casuale",
    "difficulty.club": "Club",
    "difficulty.master": "Maestro",
    "difficulty.human": "2P",
    "difficulty.aria": "Avversario",
    "mode.two_players": "2 giocatori",
    "turn.thinking": "Sto pensando",
    "turn.searching": "calcolo…",
    "turn.game_over": "Partita finita",
    "turn.check_advice_king": "il re deve muoversi",
    "turn.check_advice_any": "muovi il re, blocca o cattura",
    "turn.check_replies.one": "1 mossa legale — {advice}",
    "turn.check_replies.other": "{n} mosse legali — {advice}",
    "button.new": "Nuova partita",
    "button.undo": "Annulla",
    "button.flip": "Capovolgi",
    "button.reset_view": "Reimposta vista",
    "button.reset_view_title": "Reimposta camera (R)",
    "keyhint.new": "Nuova partita",
    "keyhint.undo": "Annulla",
    "keyhint.flip": "Capovolgi scacchiera",
    "promo.title": "Promuovi in",
    "promo.aria": "Scegli la promozione",
    "board.aria": "Scacchiera 3D",
    "eval.title": "Valutazione del motore",
    "footer.hint": "Trascina un pezzo per muovere · trascina lo sfondo per ruotare · scorri per lo zoom",
    "chip.sound": "Audio",
    "chip.music": "Musica",
    "chip.music_title": "Attiva o disattiva la musica",
    "chip.haptics": "Vibrazione",
    "language.label": "Lingua",
    "language.aria": "Lingua",
    "music.heading": "Musica",
    "music.settings": "Impostazioni musica",
    "music.now_playing": "In riproduzione",
    "music.choice_aria": "Scelta musicale",
    "music.choose": "SCEGLI MUSICA",
    "music.next": "Avanti",
    "music.credits": "Crediti musicali",
    "music.volume": "Volume",
    "music.done": "Fatto",
    "music.off": "Musica spenta",
    "music.unavailable": "Musica non disponibile",
    "music.loading": "Caricamento musica…",
    "music.loading_short": "Caricamento…",
    "music.no_tracks": "Nessun brano {genre} trovato",
    "music.no_tracks_genre": "Nessun brano in questo genere",
    "music.library_error": "Libreria musicale non disponibile",
    "music.library_error_byline": "Impossibile caricare la libreria musicale",
    "music.untitled": "Senza titolo",
    "music.fallback": "Musica",
    "music.byline.synth": "Sintetizzata nell'app",
    "music.mode.off": "Spento",
    "music.mode.jazz": "Jazz",
    "music.mode.classical": "Classico",
    "music.mode.ivory": "Ivory Avenue",
}

TRANSLATIONS = {"en": ENGLISH, "it": ITALIAN}


def normalise_language(value, default: str = DEFAULT_LANGUAGE) -> str:
    """Return a supported language code, falling back to English."""
    if value is None:
        return default if default in LANGUAGE_KEYS else DEFAULT_LANGUAGE
    text = str(value).strip().lower().replace("_", "-")
    if text.startswith("italian"):
        text = "it"
    if text.startswith("english"):
        text = "en"
    short = text.split("-", 1)[0]
    if short in LANGUAGE_KEYS:
        return short
    return default if default in LANGUAGE_KEYS else DEFAULT_LANGUAGE


def language_label(language) -> str:
    return LANGUAGE_LABELS.get(normalise_language(language), language)


def tr(language, key: str, count: int | None = None, **params) -> str:
    """Translate ``key`` for ``language`` and interpolate ``{name}`` values.

    With ``count`` the catalogue looks up ``key.one`` / ``key.other`` first.
    """
    language = normalise_language(language)
    lookup = key
    if count is not None:
        lookup = f"{key}.{'one' if count == 1 else 'other'}"
    catalog = TRANSLATIONS.get(language, ENGLISH)
    text = catalog.get(lookup)
    if text is None:
        text = ENGLISH.get(lookup)
    if text is None:
        text = ENGLISH.get(key, key)
    for name, value in params.items():
        text = text.replace("{" + name + "}", str(value))
    return text


translate = tr


def stored_language(state_dir: str | None = None) -> str:
    return normalise_language(load_settings(state_dir).get(LANGUAGE_SETTING))


def save_language(language, state_dir: str | None = None) -> str:
    code = normalise_language(language)
    save_setting(state_dir, LANGUAGE_SETTING, code)
    return code
