import html
import secrets

import chess
import chess.pgn
import streamlit as st
import streamlit.components.v1 as components

from account_store import (
    AccountStore,
    DuplicateUsernameError,
    get_account_store,
)
from chess_ai import choose_move
from online_rooms import get_room_manager


SITE_THEMES = {
    "Светлая": {
        "app": "linear-gradient(135deg, #f7f6f0 0%, #efeee5 100%)",
        "sidebar": "rgba(235, 239, 231, .96)", "text": "#1f2924", "heading": "#26382f",
        "muted": "#738078", "line": "rgba(80, 100, 86, .14)", "panel": "rgba(255, 255, 255, .58)",
        "accent": "#99503d", "accent_from": "#b9674d", "accent_to": "#99503d",
    },
    "Темная": {
        "app": "linear-gradient(145deg, #171c1a 0%, #111513 100%)",
        "sidebar": "rgba(31, 38, 35, .98)", "text": "#edf1ec", "heading": "#f1eee5",
        "muted": "#aab6ae", "line": "rgba(207, 218, 210, .10)", "panel": "rgba(42, 49, 45, .78)",
        "accent": "#c47b62", "accent_from": "#c47b62", "accent_to": "#9a5946",
    },
    "Песочная": {
        "app": "linear-gradient(135deg, #f5eddf 0%, #e9dcc6 100%)",
        "sidebar": "rgba(237, 223, 198, .96)", "text": "#493729", "heading": "#5b4432",
        "muted": "#806d58", "line": "rgba(123, 99, 72, .16)", "panel": "rgba(255, 250, 241, .68)",
        "accent": "#9a6545", "accent_from": "#b77a55", "accent_to": "#94583d",
    },
}

PIECE_THEMES = {
    "Классика": "cburnett",
    "Альфа": "alpha",
    "Мерида": "merida",
    "Шахматы": "chessnut",
}

BOARD_THEMES = {
    "Классическая": ("#f0d9b5", "#b58863", "#d8b56a", "#a88948", "#b6c79a", "#7b9b70", "#e68d6d"),
    "Зеленая": ("#dce7dc", "#526e5d", "#dfb86e", "#a88743", "#abc79e", "#789b70", "#e68d6d"),
    "Синяя": ("#d9e6ef", "#66839a", "#ddb66f", "#9a7b45", "#9fc1d5", "#668da4", "#df8a70"),
}

PIECE_GLYPH = {
    (chess.WHITE, chess.KING): "♔",
    (chess.WHITE, chess.QUEEN): "♕",
    (chess.WHITE, chess.ROOK): "♖",
    (chess.WHITE, chess.BISHOP): "♗",
    (chess.WHITE, chess.KNIGHT): "♘",
    (chess.WHITE, chess.PAWN): "♙",
    (chess.BLACK, chess.KING): "♚",
    (chess.BLACK, chess.QUEEN): "♛",
    (chess.BLACK, chess.ROOK): "♜",
    (chess.BLACK, chess.BISHOP): "♝",
    (chess.BLACK, chess.KNIGHT): "♞",
    (chess.BLACK, chess.PAWN): "♟",
}


st.set_page_config(
    page_title="Шахматы против ИИ и друзей",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700&family=Playfair+Display:wght@600&display=swap');
    :root { --ink: #1f2924; --muted: #68766e; --line: #dde3dc; --clay: #aa5b43; --cream: #f3f1e8; --sage: #748b77; }
    .stApp {
        background:
            radial-gradient(circle at 78% 12%, rgba(170, 91, 67, .07), transparent 24rem),
            linear-gradient(135deg, #f7f6f0 0%, #efeee5 100%);
        color: var(--ink);
        font-family: "Manrope", sans-serif;
    }
    .block-container { max-width: 1500px !important; padding: 2.35rem 1.4rem 1.5rem !important; }
    [data-testid="stHeader"] { background: transparent; }
    [data-testid="stSidebar"] {
        background: rgba(235, 239, 231, .94);
        border-right: 1px solid rgba(80, 100, 86, .14);
        width: 19rem !important;
    }
    [data-testid="stSidebar"] > div { padding-top: 1.6rem; }
    h1, h2, h3, h4 { font-family: "Playfair Display", Georgia, serif; color: #26382f; }
    h1 { margin: .15rem 0 !important; font-size: 2.1rem !important; line-height: 1.1 !important; }
    h4 { font-size: 1.24rem !important; }
    .eyebrow { color: var(--clay); font-size: .72rem; font-weight: 800; letter-spacing: .16em; }
    .board-label { margin-bottom: .18rem; color: #738078; font-size: .68rem; font-weight: 800; letter-spacing: .18em; text-transform: uppercase; }
    .status-line {
        min-height: 3.9rem;
        display: flex;
        align-items: center;
        border: 1px solid rgba(113, 132, 119, .16);
        border-radius: 14px;
        padding: .85rem 1rem;
        margin: .55rem 0 1rem;
        background: rgba(255, 255, 255, .55);
        box-shadow: 0 10px 28px rgba(58, 73, 63, .06);
        font-weight: 700;
        font-size: .92rem;
    }
    .move-row {
        display: grid; grid-template-columns: 2.2rem 1fr 1fr; gap: .55rem;
        padding: .48rem .25rem; border-bottom: 1px solid rgba(126, 140, 129, .14);
        font-size: .9rem; font-variant-numeric: tabular-nums;
    }
    .move-row:hover { background: rgba(255,255,255,.48); }
    .move-number { color: #9aa49d; }
    .stButton > button {
        border-radius: 7px;
        font-weight: 700;
        border: 1px solid rgba(92, 105, 96, .14);
        box-shadow: 0 2px 8px rgba(54, 66, 58, .04);
    }
    [data-testid="stButton"] button[kind="primary"] {
        background: linear-gradient(135deg, #b9674d, #99503d);
        border: 0;
        min-height: 3rem;
        box-shadow: 0 8px 18px rgba(155, 80, 61, .16);
    }
    .st-key-chessboard {
        width: min(100%, 47rem, calc(100vh - 20rem));
        padding: 0;
        border: 0;
        border-radius: 0;
        background: transparent;
        box-shadow: none;
    }
    .st-key-chessboard [data-testid="stVerticalBlock"],
    .st-key-chessboard [data-testid="stHorizontalBlock"] { gap: 0 !important; margin: 0 !important; }
    .st-key-chessboard [data-testid="stHorizontalBlock"]:has(div[class*="st-key-square_"]) {
        display: grid !important;
        grid-template-columns: minmax(1.25rem, .36fr) repeat(8, minmax(0, 1fr)) !important;
        column-gap: 0 !important;
        margin-bottom: -1rem !important;
    }
    .st-key-chessboard [data-testid="stHorizontalBlock"]:has(div[class*="st-key-square_"]) > [data-testid="column"],
    .st-key-chessboard [data-testid="stHorizontalBlock"]:has(div[class*="st-key-square_"]) > [data-testid="stColumn"] {
        width: auto !important; max-width: none !important; flex: none !important; flex-basis: auto !important;
        min-width: 0 !important; padding: 0 !important; margin: 0 !important;
    }
    .st-key-chessboard [data-testid="column"],
    .st-key-chessboard [data-testid="stColumn"] { min-width: 0 !important; padding: 0 !important; margin: 0 !important; }
    .st-key-chessboard [data-testid="stElementContainer"] { margin: 0 !important; padding: 0 !important; }
    .st-key-chessboard div[class*="st-key-square_"] { width: 100%; margin: 0 !important; padding: 0 !important; }
    .st-key-chessboard [data-testid="stHorizontalBlock"] > [data-testid="column"]:first-child,
    .st-key-chessboard [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:first-child {
        display: flex !important; align-items: center !important; justify-content: center !important;
    }
    .rank-coordinate, .file-coordinate { color: #718078; font-size: .68rem; font-weight: 700; line-height: 1.2; text-align: center; }
    .board-files {
        display: grid; grid-template-columns: minmax(1.25rem, .36fr) repeat(8, minmax(0, 1fr));
        width: 100%; margin-top: .15rem;
    }
    .st-key-chessboard div[class*="st-key-square_"] button {
        display: block; aspect-ratio: 1 / 1; width: 100%; height: auto !important; min-height: 0 !important;
        padding: 0; border: 0; border-radius: 0; background-repeat: no-repeat !important;
        background-position: center !important; background-size: 78% 78% !important;
        color: #1f2923 !important; text-shadow: 0 1px 2px rgba(255,255,255,.55);
        box-shadow: none; transition: filter .12s ease, transform .12s ease;
    }
    .st-key-chessboard div[class*="st-key-square_"] button:hover { filter: brightness(.94); transform: scale(.985); }

    /* Dark theme */
    .stApp {
        background:
            radial-gradient(circle at 78% 8%, rgba(209, 138, 112, .08), transparent 28rem),
            linear-gradient(145deg, #171c1a 0%, #111513 100%);
        color: #edf1ec;
    }
    [data-testid="stSidebar"] {
        background: rgba(31, 38, 35, .98);
        border-right: 1px solid rgba(207, 218, 210, .08);
    }
    [data-testid="stHeader"] { background: rgba(23, 28, 26, .92); }
    h1, h2, h3, h4 { color: #f1eee5; }
    .eyebrow { color: #d18a70; }
    .board-label { color: #9aa89f; }
    .rank-coordinate, .file-coordinate { color: #aab6ae; }
    .status-line {
        border-color: rgba(211, 218, 213, .10);
        background: rgba(42, 49, 45, .78);
        box-shadow: 0 14px 32px rgba(0, 0, 0, .16);
        color: #edf1ec;
    }
    .move-row { border-bottom-color: rgba(207, 218, 210, .08); }
    .move-row:hover { background: rgba(255, 255, 255, .025); }
    .move-number { color: #7f8d84; }
    .st-key-chessboard {
        border: 0;
        background: transparent;
        box-shadow: none;
    }
    .stButton > button {
        background: #252c29;
        color: #edf1ec;
        border-color: rgba(220, 226, 222, .12);
        box-shadow: 0 3px 12px rgba(0, 0, 0, .14);
    }
    [data-testid="stButton"] button[kind="primary"] {
        background: linear-gradient(135deg, #c47b62, #9a5946);
        color: #fffaf6;
        box-shadow: 0 10px 22px rgba(0, 0, 0, .22);
    }
    [data-baseweb="radio"] div { color: #edf1ec; }
    [data-testid="stCaptionContainer"] { color: #98a69e; }
    [data-testid="stCodeBlock"] { background: #111513; border: 1px solid rgba(220, 226, 222, .08); }
    .page-hero {
        display: flex;
        align-items: flex-end;
        justify-content: space-between;
        gap: 1rem;
        padding: .8rem 0 1.15rem;
        margin-bottom: .4rem;
        border-bottom: 1px solid rgba(220, 226, 222, .09);
    }
    .page-hero h1 { margin: .15rem 0 .25rem !important; font-size: 2.45rem !important; }
    .page-hero p { color: #9aa89f; margin: 0; font-size: .92rem; }
    .hero-note {
        color: #b6c1ba;
        padding: .55rem .8rem;
        border: 1px solid rgba(220, 226, 222, .1);
        border-radius: 999px;
        background: rgba(255, 255, 255, .025);
        font-size: .78rem;
        white-space: nowrap;
    }
    .st-key-game_controls {
        padding: 1rem 1.1rem .7rem;
        margin-top: 1.15rem;
        border: 1px solid rgba(220, 226, 222, .1);
        border-radius: 14px;
        background: rgba(255, 255, 255, .025);
    }
    .st-key-game_controls [data-testid="stRadio"] { margin-bottom: .35rem; }
    .st-key-game_controls [data-testid="stButton"] button { min-height: 2.8rem; }
    .board-toolbar {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: .75rem;
        margin-bottom: .35rem;
    }
    .match-summary {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: .45rem;
        padding: .8rem 0 .45rem;
        margin-bottom: .8rem;
        border-bottom: 1px solid rgba(220, 226, 222, .08);
    }
    .summary-label { color: #89978e; font-size: .68rem; font-weight: 800; letter-spacing: .12em; }
    .summary-value { color: #edf1ec; margin-top: .2rem; font-size: 1.08rem; font-weight: 700; }
    .guide-card {
        margin-top: 1.1rem;
        padding: 1.1rem;
        border: 1px solid rgba(220, 226, 222, .08);
        border-radius: 14px;
        background: rgba(255, 255, 255, .018);
    }
    .guide-title { margin-bottom: .65rem; font-size: .92rem; font-weight: 800; }
    .guide-step { padding: .38rem 0; color: #a4b0a8; font-size: .82rem; line-height: 1.5; }
    .guide-step b { margin-right: .4rem; color: #d18a70; }

    .stApp:has(.fullscreen-marker) [data-testid="stSidebar"],
    .stApp:has(.fullscreen-marker) [data-testid="stHeader"],
    .stApp:has(.fullscreen-marker) .page-hero,
    .stApp:has(.fullscreen-marker) .st-key-game_controls { display: none !important; }
    .stApp:has(.fullscreen-marker) .block-container {
        max-width: none !important;
        padding: .5rem 1rem !important;
    }
    .stApp:has(.fullscreen-marker) [data-testid="stHorizontalBlock"]:has(.st-key-chessboard) > :is([data-testid="column"], [data-testid="stColumn"]):first-child {
        flex: 1 1 100% !important;
        width: 100% !important;
        max-width: 100% !important;
    }
    .stApp:has(.fullscreen-marker) [data-testid="stHorizontalBlock"]:has(.st-key-chessboard) > :is([data-testid="column"], [data-testid="stColumn"]):nth-child(2) {
        display: none !important;
    }
    .stApp:has(.fullscreen-marker) .st-key-chessboard {
        width: min(92vw, calc(100vh - 5.5rem), 78rem) !important;
        margin: 0 auto !important;
    }

    @media (max-width: 900px) {
        .block-container { padding: .8rem .65rem 1rem !important; }
        .page-hero { align-items: flex-start; flex-direction: column; padding-top: .25rem; }
        .page-hero h1 { font-size: 2rem !important; }
        .hero-note { white-space: normal; }
        .match-summary { grid-template-columns: repeat(3, minmax(0, 1fr)); }
        .summary-value { font-size: .9rem; }
        [data-testid="stSidebar"] { width: 17rem !important; }
        [data-testid="column"] { width: 100% !important; }
        [data-testid="stHorizontalBlock"] { flex-wrap: wrap !important; }
        [data-testid="stHorizontalBlock"]:has(.st-key-chessboard) > [data-testid="column"] { flex: 1 1 100% !important; }
        .st-key-chessboard { width: 100% !important; }
        .st-key-chessboard [data-testid="stHorizontalBlock"]:has(div[class*="st-key-square_"]) {
            grid-template-columns: minmax(.8rem, .32fr) repeat(8, minmax(0, 1fr)) !important;
        }
        .status-line { min-height: 3.2rem; }
        .rank-coordinate, .file-coordinate { font-size: .58rem; }
        .stApp:has(.fullscreen-marker) .block-container { padding: .35rem !important; }
        .stApp:has(.fullscreen-marker) .st-key-chessboard {
            width: min(98vw, calc(100vh - 4.5rem)) !important;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

if "site_theme" not in st.session_state:
    st.session_state.site_theme = "Темная"
if "board_theme" not in st.session_state:
    st.session_state.board_theme = "Зеленая"

site_theme = st.session_state.site_theme
board_theme = st.session_state.board_theme
site = SITE_THEMES[site_theme]
st.markdown(
    f"""
    <style>
    .stApp {{ background: {site['app']} !important; color: {site['text']} !important; }}
    [data-testid="stSidebar"] {{ background: {site['sidebar']} !important; border-right: 1px solid {site['line']} !important; }}
    [data-testid="stHeader"] {{ background: {site['sidebar']} !important; }}
    h1, h2, h3, h4 {{ color: {site['heading']} !important; }}
    .eyebrow {{ color: {site['accent']} !important; }}
    .board-label, .rank-coordinate, .file-coordinate {{ color: {site['muted']} !important; }}
    .status-line {{ background: {site['panel']} !important; border-color: {site['line']} !important; color: {site['text']} !important; }}
    .move-row {{ border-bottom-color: {site['line']} !important; }}
    .stButton > button {{ background: {site['panel']} !important; color: {site['text']} !important; border-color: {site['line']} !important; }}
    [data-testid="stButton"] button[kind="primary"] {{ background: linear-gradient(135deg, {site['accent_from']}, {site['accent_to']}) !important; color: #fffaf6 !important; }}
    [data-baseweb="radio"] div {{ color: {site['text']} !important; }}
    [data-testid="stCaptionContainer"] {{ color: {site['muted']} !important; }}
    .page-hero {{ border-bottom-color: {site['line']} !important; }}
    .page-hero p {{ color: {site['muted']} !important; }}
    .hero-note, .st-key-game_controls {{ color: {site['text']} !important; border-color: {site['line']} !important; }}
    .hero-note, .st-key-game_controls {{ background-color: {site['panel']} !important; }}
    .match-summary {{ border-bottom-color: {site['line']} !important; }}
    .summary-label {{ color: {site['muted']} !important; }}
    .summary-value {{ color: {site['text']} !important; }}
    .guide-card {{ border-color: {site['line']} !important; background-color: {site['panel']} !important; }}
    .guide-title {{ color: {site['text']} !important; }}
    .guide-step {{ color: {site['muted']} !important; }}
    .guide-step b {{ color: {site['accent']} !important; }}
    </style>
    """,
    unsafe_allow_html=True,
)


def start_game(color_name: str, depth_name: str) -> None:
    st.session_state.board = chess.Board()
    st.session_state.human_color = chess.WHITE if color_name == "Белые" else chess.BLACK
    st.session_state.search_depth = {"Простая": 1, "Обычная": 2, "Сильная": 3}[depth_name]
    st.session_state.selected_square = None
    st.session_state.promotion_choice = "Ферзь"
    st.session_state.started = True
    st.session_state.active_game_id = secrets.token_urlsafe(18)
    st.session_state.active_game_account_id = st.session_state.get("account_id")


def save_finished_game(
    account_store: AccountStore,
    board: chess.Board,
    external_id: str,
    mode: str,
    white_user_id: int | None,
    black_user_id: int | None,
    winner_user_id: int | None,
    white_name: str,
    black_name: str,
) -> bool:
    result = board.result(claim_draw=True)
    if result == "*":
        return False
    pgn_game = chess.pgn.Game.from_board(board)
    pgn_game.headers["White"] = white_name
    pgn_game.headers["Black"] = black_name
    pgn_game.headers["Result"] = result
    return account_store.save_game(
        external_id=external_id,
        mode=mode,
        white_user_id=white_user_id,
        black_user_id=black_user_id,
        winner_user_id=winner_user_id,
        result=result,
        pgn=str(pgn_game),
    )


if "board" not in st.session_state:
    st.session_state.board = chess.Board()
    st.session_state.human_color = chess.WHITE
    st.session_state.search_depth = 2
    st.session_state.started = False
if "player_id" not in st.session_state:
    st.session_state.player_id = secrets.token_hex(12)
if "selected_square" not in st.session_state:
    st.session_state.selected_square = None
if "piece_theme" not in st.session_state:
    st.session_state.piece_theme = "Классика"
if "sound_enabled" not in st.session_state:
    st.session_state.sound_enabled = True
if "promotion_choice" not in st.session_state:
    st.session_state.promotion_choice = "Ферзь"
if "game_mode" not in st.session_state:
    st.session_state.game_mode = "Против ИИ"
if "last_game_mode" not in st.session_state:
    st.session_state.last_game_mode = st.session_state.game_mode
if "board_fullscreen" not in st.session_state:
    st.session_state.board_fullscreen = False
if "side_choice" not in st.session_state:
    st.session_state.side_choice = "Белые"
if "difficulty" not in st.session_state:
    st.session_state.difficulty = "Обычная"
if "account_id" not in st.session_state:
    st.session_state.account_id = None
if "active_game_id" not in st.session_state:
    st.session_state.active_game_id = None
if "active_game_account_id" not in st.session_state:
    st.session_state.active_game_account_id = None
if "saved_game_ids" not in st.session_state:
    st.session_state.saved_game_ids = set()

room_manager = get_room_manager()
account_store = get_account_store()
active_account = (
    account_store.get_account(st.session_state.account_id)
    if st.session_state.account_id is not None
    else None
)
if active_account is None:
    st.session_state.account_id = None

with st.sidebar:
    st.markdown('<div class="eyebrow">АККАУНТ</div>', unsafe_allow_html=True)
    if active_account:
        st.markdown(f"**{html.escape(active_account['username'])}**")
        stats = account_store.get_profile_stats(active_account["id"])
        stat_columns = st.columns(2)
        stat_columns[0].metric("Партии", stats["games"])
        stat_columns[1].metric("Победы", stats["wins"])
        st.caption(f"Ничьи: {stats['draws']} · Поражения: {stats['losses']}")
        history = account_store.get_recent_games(active_account["id"])
        if not history:
            st.caption("Завершенные партии появятся здесь.")
        for game_index, game in enumerate(history):
            opponent = game["opponent"] or ("ИИ" if game["mode"] == "ai" else "Гость")
            played_at = game["played_at"][:10]
            st.markdown(
                f"**{html.escape(game['outcome'])}** · "
                f"{html.escape(opponent)} · {played_at}"
            )
            with st.expander(f"Запись PGN · {played_at} · {game_index + 1}"):
                st.code(game["pgn"], language="text")
        if st.button("Выйти из аккаунта", use_container_width=True):
            st.session_state.account_id = None
            st.rerun()
    else:
        login_tab, register_tab = st.tabs(["Войти", "Создать"])
        with login_tab:
            with st.form("account_login_form"):
                login_name = st.text_input("Логин", key="account_login_name")
                login_password = st.text_input("Пароль", type="password", key="account_login_password")
                login_submitted = st.form_submit_button("Войти", use_container_width=True)
            if login_submitted:
                try:
                    user = account_store.authenticate(login_name, login_password)
                except ValueError as error:
                    st.error(str(error))
                else:
                    if user is None:
                        st.error("Неверный логин или пароль.")
                    else:
                        st.session_state.account_id = user["id"]
                        st.rerun()
        with register_tab:
            with st.form("account_register_form"):
                register_name = st.text_input("Логин", key="account_register_name")
                register_password = st.text_input(
                    "Пароль (не менее 8 символов)",
                    type="password",
                    key="account_register_password",
                )
                register_submitted = st.form_submit_button("Создать аккаунт", use_container_width=True)
            if register_submitted:
                try:
                    user = account_store.create_account(register_name, register_password)
                except DuplicateUsernameError as error:
                    st.error(str(error))
                except ValueError as error:
                    st.error(str(error))
                else:
                    st.session_state.account_id = user["id"]
                    st.success("Аккаунт создан.")
                    st.rerun()
        st.caption("Без входа можно играть как гость; гостевые партии не сохраняются.")

    st.markdown("---")
    st.markdown('<div class="eyebrow">ОФОРМЛЕНИЕ</div>', unsafe_allow_html=True)
    site_theme = st.selectbox(
        "Цвет сайта",
        list(SITE_THEMES),
        key="site_theme",
        help="Меняет цвета фона и панелей приложения.",
    )
    board_theme = st.selectbox(
        "Цвет доски",
        list(BOARD_THEMES),
        key="board_theme",
        help="Выберите палитру клеток, подсветки ходов останутся заметными.",
    )
    st.selectbox(
        "Фигуры",
        list(PIECE_THEMES),
        key="piece_theme",
        help="Меняет рисунок шахматных фигур на доске.",
    )
    st.toggle(
        "Звуки ходов",
        key="sound_enabled",
        help="Включает тихие сигналы для ходов, взятий и шаха.",
    )

    st.markdown("---")
    st.caption("Настройки оформления применяются сразу.")

st.markdown(
    """
    <div class="page-hero">
        <div>
            <div class="eyebrow">ВАША ШАХМАТНАЯ КОМНАТА</div>
            <h1>Шахматы</h1>
            <p>Спокойная партия против ИИ или вызов другу — выбирайте темп и играйте.</p>
        </div>
        <div class="hero-note">♟ &nbsp; Играйте в своем ритме</div>
    </div>
    """,
    unsafe_allow_html=True,
)


@st.fragment(run_every="3s" if st.session_state.game_mode == "Онлайн с другом" else None)
def render_game() -> None:
    mode = st.session_state.game_mode
    room_code = st.session_state.get("room_code") if mode == "Онлайн с другом" else None
    opponent_connected = True
    room_snapshot = None

    if mode == "Против ИИ":
        board = st.session_state.board
        human_color = st.session_state.human_color
        game_started = st.session_state.started
        if game_started and not board.is_game_over(claim_draw=True) and board.turn != human_color:
            with st.spinner("ИИ обдумывает ход..."):
                ai_move = choose_move(board, st.session_state.search_depth)
            if ai_move is not None:
                st.session_state.last_sound_event = (
                    "check" if board.gives_check(ai_move)
                    else "capture" if board.is_capture(ai_move)
                    else "move"
                )
                board.push(ai_move)
                st.session_state.selected_square = None
            st.rerun()
    else:
        room_issue = None
        room_snapshot = room_manager.get_snapshot(room_code, st.session_state.player_id) if room_code else None
        if room_snapshot is None:
            board = chess.Board()
            human_color = st.session_state.human_color
            game_started = False
            opponent_connected = False
            if room_code:
                room_issue = "Комната не найдена или сброшена. Создайте новую."
            else:
                room_issue = "Создайте комнату или введите код друга в настройках под доской."
        else:
            board = room_snapshot["board"]
            human_color = room_snapshot["color"]
            opponent_connected = room_snapshot["opponent_connected"]
            game_started = opponent_connected

    game_over = board.is_game_over(claim_draw=True)
    game_saved = False
    saved_game_ids = set(st.session_state.saved_game_ids)
    if game_over:
        white_user_id = None
        black_user_id = None
        winner_user_id = None
        external_id = None
        white_name = "Гость"
        black_name = "Гость"
        if mode == "Против ИИ":
            account_id = st.session_state.active_game_account_id
            active_game_id = st.session_state.active_game_id
            if account_id is not None and active_game_id:
                human_account = account_store.get_account(account_id)
                if human_account:
                    username = human_account["username"]
                    white_user_id = account_id if human_color == chess.WHITE else None
                    black_user_id = account_id if human_color == chess.BLACK else None
                    white_name = username if human_color == chess.WHITE else "ИИ"
                    black_name = username if human_color == chess.BLACK else "ИИ"
                    if board.is_checkmate() and board.turn != human_color:
                        winner_user_id = account_id
                    external_id = f"ai:{active_game_id}"
        elif room_snapshot and opponent_connected:
            white_user_id = room_snapshot["white_account_id"]
            black_user_id = room_snapshot["black_account_id"]
            if white_user_id is not None or black_user_id is not None:
                white_account = account_store.get_account(white_user_id) if white_user_id else None
                black_account = account_store.get_account(black_user_id) if black_user_id else None
                white_name = white_account["username"] if white_account else "Гость"
                black_name = black_account["username"] if black_account else "Гость"
                if board.is_checkmate():
                    winner_user_id = white_user_id if not board.turn else black_user_id
                external_id = f"online:{room_snapshot['id']}"

        if external_id and external_id not in saved_game_ids:
            game_saved = save_finished_game(
                account_store=account_store,
                board=board,
                external_id=external_id,
                mode="ai" if mode == "Против ИИ" else "online",
                white_user_id=white_user_id,
                black_user_id=black_user_id,
                winner_user_id=winner_user_id,
                white_name=white_name,
                black_name=black_name,
            )
            saved_game_ids.add(external_id)
            st.session_state.saved_game_ids = saved_game_ids

    if game_saved:
        st.success("Завершенная партия сохранена в профиле.")
    if not opponent_connected:
        status_text = "Ожидаем соперника."
    elif board.is_checkmate():
        winner = "белые" if board.turn == chess.BLACK else "черные"
        status_text = f"Мат. Победили {winner}."
    elif board.is_stalemate():
        status_text = "Пат. Ничья."
    elif board.is_insufficient_material() or board.can_claim_draw():
        status_text = "Позиция может быть объявлена ничьей."
    elif board.is_check():
        status_text = "Шах! Ход " + ("белых" if board.turn else "черных") + "."
    else:
        status_text = "Ход " + ("белых" if board.turn else "черных") + "."

    left, right = st.columns([1.8, 1], gap="large")
    with left:
        if st.session_state.board_fullscreen:
            st.markdown('<div class="fullscreen-marker"></div>', unsafe_allow_html=True)
        toolbar, _ = st.columns([1, 3])
        with toolbar:
            fullscreen_label = "Вернуться к партии" if st.session_state.board_fullscreen else "Во весь экран"
            if st.button(fullscreen_label, key="toggle_board_fullscreen", use_container_width=True):
                st.session_state.board_fullscreen = not st.session_state.board_fullscreen
                st.rerun(scope="app")
        st.markdown('<div class="board-label">ДОСКА</div>', unsafe_allow_html=True)
        selected = st.session_state.selected_square
        legal_targets = {
            move.to_square for move in board.legal_moves
            if selected is not None and move.from_square == selected
        }
        last_move = board.move_stack[-1] if board.move_stack else None
        light_square, dark_square, last_light, last_dark, target_light, target_dark, selected_color = BOARD_THEMES[st.session_state.board_theme]
        square_css = []
        for square in chess.SQUARES:
            file_index = chess.square_file(square)
            rank_index = chess.square_rank(square)
            is_light = (file_index + rank_index) % 2 == 0
            background = light_square if is_light else dark_square
            if last_move and square in (last_move.from_square, last_move.to_square):
                background = last_light if is_light else last_dark
            if square in legal_targets:
                background = target_light if is_light else target_dark
            if square == selected:
                background = selected_color
            piece = board.piece_at(square)
            image = "none"
            if piece:
                color_code = "w" if piece.color == chess.WHITE else "b"
                piece_code = color_code + piece.symbol().upper()
                piece_set = PIECE_THEMES[st.session_state.piece_theme]
                image = (
                    'url("https://raw.githubusercontent.com/lichess-org/lila/master/'
                    f'public/piece/{piece_set}/{piece_code}.svg")'
                )
            square_css.append(
                f".st-key-square_{square} button {{ background-color: {background} !important; "
                f"background-image: {image} !important; }}"
            )
        st.markdown("<style>" + "".join(square_css) + "</style>", unsafe_allow_html=True)

        rank_order = range(7, -1, -1) if human_color == chess.WHITE else range(8)
        file_order = range(8) if human_color == chess.WHITE else range(7, -1, -1)
        with st.container(key="chessboard"):
            for rank_index in rank_order:
                row = st.columns([0.36] + [1] * 8, gap=None)
                with row[0]:
                    st.markdown(f'<div class="rank-coordinate">{rank_index + 1}</div>', unsafe_allow_html=True)
                for cell, file_index in zip(row[1:], file_order):
                    square = chess.square(file_index, rank_index)
                    piece = board.piece_at(square)
                    label = ""
                    with cell:
                        clicked = st.button(
                            label,
                            key=f"square_{square}",
                            use_container_width=True,
                            disabled=(
                                not game_started or not opponent_connected or game_over or board.turn != human_color
                            ),
                            help=chess.square_name(square),
                        )
                    if clicked:
                        if selected is not None:
                            candidates = [
                                move for move in board.legal_moves
                                if move.from_square == selected and move.to_square == square
                            ]
                            if candidates:
                                promotion_choice = st.session_state.get("promotion_choice", "Ферзь")
                                promotion_types = {
                                    "Ферзь": chess.QUEEN,
                                    "Ладья": chess.ROOK,
                                    "Слон": chess.BISHOP,
                                    "Конь": chess.KNIGHT,
                                }
                                selected_promotion = promotion_types[promotion_choice]
                                move = next(
                                    (item for item in candidates if item.promotion == selected_promotion),
                                    candidates[0],
                                )
                                if mode == "Против ИИ":
                                    st.session_state.last_sound_event = (
                                        "check" if board.gives_check(move)
                                        else "capture" if board.is_capture(move)
                                        else "move"
                                    )
                                    board.push(move)
                                else:
                                    st.session_state.last_sound_event = "move"
                                    room_manager.play_move(room_code, st.session_state.player_id, move.uci())
                                st.session_state.selected_square = None
                            elif piece and piece.color == human_color:
                                st.session_state.selected_square = square
                            else:
                                st.session_state.selected_square = None
                        elif piece and piece.color == human_color:
                            st.session_state.selected_square = square
                        st.rerun()
            shown_files = "abcdefgh" if human_color == chess.WHITE else "hgfedcba"
            file_labels = "".join(f'<span class="file-coordinate">{file_name}</span>' for file_name in shown_files)
            st.markdown(
                f'<div class="board-files"><span></span>{file_labels}</div>',
                unsafe_allow_html=True,
            )

        with st.container(key="game_controls"):
            st.markdown('<div class="eyebrow">НАСТРОЙКИ ПАРТИИ</div>', unsafe_allow_html=True)
            game_mode = st.radio(
                "Режим игры",
                ["Против ИИ", "Онлайн с другом"],
                key="game_mode",
                horizontal=True,
                help="Выберите игру против компьютера или партию с другом.",
            )
            if st.session_state.get("last_game_mode") != game_mode:
                st.session_state.selected_square = None
                st.session_state.last_game_mode = game_mode
                st.rerun(scope="app")

            if game_mode == "Против ИИ":
                st.caption("Войдите, чтобы сохранить партию в профиле. Настройте сторону и силу соперника.")
                if st.session_state.board.move_stack:
                    st.caption(f"Сыграно ходов: {len(st.session_state.board.move_stack)}")
                settings = st.columns([1, 1.15, 1], vertical_alignment="bottom")
                with settings[0]:
                    st.radio("Ваш цвет", ["Белые", "Черные"], key="side_choice", horizontal=True)
                with settings[1]:
                    st.select_slider(
                        "Сила ИИ",
                        options=["Простая", "Обычная", "Сильная"],
                        key="difficulty",
                        help="Сильный уровень анализирует позицию глубже и может думать дольше.",
                    )
                with settings[2]:
                    button_text = "Заново" if st.session_state.board.move_stack else "Играть"
                    if st.button(button_text, type="primary", use_container_width=True, key="start_game_under_board"):
                        start_game(st.session_state.side_choice, st.session_state.difficulty)
                        st.rerun()
            else:
                if room_issue:
                    st.info(room_issue)
                st.caption("Создайте комнату и поделитесь кодом или подключитесь по коду друга.")
                room_actions = st.columns([1, 1.2])
                with room_actions[0]:
                    if st.button("Создать комнату", type="primary", use_container_width=True):
                        st.session_state.room_code = room_manager.create_room(
                            st.session_state.player_id,
                            st.session_state.account_id,
                        )
                        st.session_state.selected_square = None
                        st.rerun()
                with room_actions[1]:
                    with st.form("join_room_form"):
                        code_to_join = st.text_input("Код комнаты", max_chars=6).strip().upper()
                        join_submitted = st.form_submit_button("Войти в комнату", use_container_width=True)
                    if join_submitted:
                        joined, message = room_manager.join_room(
                            code_to_join,
                            st.session_state.player_id,
                            st.session_state.account_id,
                        )
                        st.session_state.room_notice = (joined, message)
                        if joined:
                            st.session_state.room_code = code_to_join
                            st.session_state.selected_square = None
                        st.rerun()
                if st.session_state.get("room_notice"):
                    joined, message = st.session_state.room_notice
                    (st.success if joined else st.error)(message)
                if st.session_state.get("room_code"):
                    st.caption("Код для друга:")
                    st.code(st.session_state.room_code)
                st.caption("Комнаты хранятся в памяти сервера и сбрасываются при перезапуске.")

    with right:
        st.markdown('<div class="board-label">ПАРТИЯ</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="status-line">{html.escape(status_text)}</div>', unsafe_allow_html=True)
        player_side = "Белые" if human_color == chess.WHITE else "Черные"
        game_label = "ИИ" if mode == "Против ИИ" else "Друг"
        st.markdown(
            '<div class="match-summary">'
            f'<div><div class="summary-label">РЕЖИМ</div><div class="summary-value">{game_label}</div></div>'
            f'<div><div class="summary-label">СТОРОНА</div><div class="summary-value">{player_side}</div></div>'
            f'<div><div class="summary-label">ХОД</div><div class="summary-value">{board.fullmove_number}</div></div>'
            '</div>',
            unsafe_allow_html=True,
        )
        promotion_moves = []
        if selected is not None:
            promotion_moves = [move for move in board.legal_moves if move.from_square == selected and move.promotion]
        if promotion_moves:
            st.selectbox(
                "Превратить пешку в",
                ["Ферзь", "Ладья", "Слон", "Конь"],
                key="promotion_choice",
            )
        if mode == "Против ИИ" and st.button(
            "Отменить ход", disabled=not board.move_stack or game_over, use_container_width=True
        ):
            if board.turn == human_color:
                board.pop()
                if board.move_stack:
                    board.pop()
            else:
                board.pop()
            st.session_state.selected_square = None
            st.rerun()
        st.markdown("#### История ходов")
        if not board.move_stack:
            st.caption("Ходы появятся здесь.")
            st.markdown(
                '<div class="guide-card">'
                '<div class="guide-title">Первый ход — за вами</div>'
                '<div class="guide-step"><b>01</b> Выберите свою фигуру на доске.</div>'
                '<div class="guide-step"><b>02</b> Доступные клетки подсветятся.</div>'
                '<div class="guide-step"><b>03</b> Нажмите клетку, куда хотите пойти.</div>'
                '</div>',
                unsafe_allow_html=True,
            )
        else:
            replay = chess.Board()
            rows = []
            for move_index, move in enumerate(board.move_stack):
                san = replay.san(move)
                replay.push(move)
                if move_index % 2 == 0:
                    rows.append([str(move_index // 2 + 1), san, ""])
                else:
                    rows[-1][2] = san
            for number, white_move, black_move in rows[-12:]:
                st.markdown(
                    '<div class="move-row"><span class="move-number">'
                    + html.escape(number)
                    + "</span><span>"
                    + html.escape(white_move)
                    + "</span><span>"
                    + html.escape(black_move)
                    + "</span></div>",
                    unsafe_allow_html=True,
                )


if st.session_state.get("sound_enabled", True) and st.session_state.get("last_sound_event"):
    sound_event = st.session_state.last_sound_event
    st.session_state.last_sound_event = None
    frequencies = {"move": 440, "capture": 320, "check": 620}
    frequency = frequencies.get(sound_event, 440)
    components.html(
        f"""
        <script>
        const context = new (window.AudioContext || window.webkitAudioContext)();
        const oscillator = context.createOscillator();
        const gain = context.createGain();
        oscillator.frequency.value = {frequency};
        oscillator.type = 'sine';
        gain.gain.setValueAtTime(0.0001, context.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.08, context.currentTime + 0.015);
        gain.gain.exponentialRampToValueAtTime(0.0001, context.currentTime + 0.12);
        oscillator.connect(gain);
        gain.connect(context.destination);
        oscillator.start();
        oscillator.stop(context.currentTime + 0.13);
        </script>
        """,
        height=0,
    )


render_game()
