import html
import secrets

import chess
import streamlit as st

from chess_ai import choose_move
from online_rooms import get_room_manager


st.set_page_config(
    page_title="Шахматы против ИИ и друзей",
    page_icon="♟",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .stApp { background: #f5f4ee; color: #202a24; }
    .block-container { padding-top: .8rem !important; padding-bottom: .35rem !important; }
    [data-testid="stHeader"] { background: transparent; }
    [data-testid="stSidebar"] { background: #e9eee7; border-right: 1px solid #d5ddd3; }
    h1, h2, h3 { font-family: Georgia, "Times New Roman", serif; color: #20372d; }
    h1 { margin: .15rem 0 !important; font-size: 2rem !important; line-height: 1.1 !important; }
    .eyebrow { color: #b65f46; font-size: .75rem; font-weight: 700; letter-spacing: .12em; }
    .board-label { color: #52635a; font-size: .78rem; font-weight: 700; letter-spacing: .08em; }
    .status-line { border-top: 1px solid #d8ded5; border-bottom: 1px solid #d8ded5; padding: .8rem 0; margin: .7rem 0 1rem; }
    .move-row { display: grid; grid-template-columns: 2rem 1fr 1fr; gap: .6rem; padding: .32rem .15rem; border-bottom: 1px solid #e6e9e3; font-variant-numeric: tabular-nums; }
    .move-number { color: #8a958c; }
    .stButton > button { border-radius: 4px; }
    .st-key-chessboard { width: min(100%, 38rem, calc(100vh - 17rem)); }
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
    .rank-coordinate, .file-coordinate { color: #52635a; font-size: .7rem; line-height: 1.2; text-align: center; }
    .board-files {
        display: grid; grid-template-columns: minmax(1.25rem, .36fr) repeat(8, minmax(0, 1fr));
        width: 100%; margin-top: .15rem;
    }
    .st-key-chessboard div[class*="st-key-square_"] button {
        display: block; aspect-ratio: 1 / 1; width: 100%; height: auto !important; min-height: 0 !important;
        padding: 0; border: 0; border-radius: 0; background-repeat: no-repeat !important;
        background-position: center !important; background-size: 82% 82% !important;
        color: transparent !important; box-shadow: none; transition: filter .12s ease;
    }
    .st-key-chessboard div[class*="st-key-square_"] button:hover { filter: brightness(.91); }
    </style>
    """,
    unsafe_allow_html=True,
)


def start_game(color_name: str, depth_name: str) -> None:
    st.session_state.board = chess.Board()
    st.session_state.human_color = chess.WHITE if color_name == "Белые" else chess.BLACK
    st.session_state.search_depth = {"Простая": 1, "Обычная": 2, "Сильная": 3}[depth_name]
    st.session_state.selected_square = None
    st.session_state.started = True


if "board" not in st.session_state:
    st.session_state.board = chess.Board()
    st.session_state.human_color = chess.WHITE
    st.session_state.search_depth = 2
    st.session_state.started = False
if "player_id" not in st.session_state:
    st.session_state.player_id = secrets.token_hex(12)
if "selected_square" not in st.session_state:
    st.session_state.selected_square = None

room_manager = get_room_manager()

with st.sidebar:
    st.markdown('<div class="eyebrow">РЕЖИМ ИГРЫ</div>', unsafe_allow_html=True)
    game_mode = st.radio("Соперник", ["Против ИИ", "Онлайн с другом"], key="game_mode")
    if st.session_state.get("last_game_mode") != game_mode:
        st.session_state.selected_square = None
        st.session_state.last_game_mode = game_mode

    if game_mode == "Против ИИ":
        side_choice = st.radio("Ваш цвет", ["Белые", "Черные"], horizontal=True)
        difficulty = st.select_slider("Сила ИИ", options=["Простая", "Обычная", "Сильная"], value="Обычная")
        if st.button("Новая партия", type="primary", use_container_width=True):
            start_game(side_choice, difficulty)
            st.rerun()
        st.caption("ИИ работает локально. Ключ API не нужен.")
    else:
        st.caption("Откройте эту же ссылку на двух устройствах.")
        if st.button("Создать комнату", type="primary", use_container_width=True):
            st.session_state.room_code = room_manager.create_room(st.session_state.player_id)
            st.session_state.selected_square = None
            st.rerun()
        with st.form("join_room_form"):
            code_to_join = st.text_input("Код комнаты", max_chars=6).strip().upper()
            join_submitted = st.form_submit_button("Войти в комнату", use_container_width=True)
        if join_submitted:
            joined, message = room_manager.join_room(code_to_join, st.session_state.player_id)
            st.session_state.room_notice = (joined, message)
            if joined:
                st.session_state.room_code = code_to_join
                st.session_state.selected_square = None
            st.rerun()
        if st.session_state.get("room_notice"):
            joined, message = st.session_state.room_notice
            (st.success if joined else st.error)(message)
        if st.session_state.get("room_code"):
            st.caption("Передайте код второму игроку:")
            st.code(st.session_state.room_code)
        st.caption("Комнаты хранятся в памяти сервера и сбрасываются при его перезапуске.")


@st.fragment(run_every="2s")
def render_game() -> None:
    mode = st.session_state.game_mode
    room_code = st.session_state.get("room_code") if mode == "Онлайн с другом" else None
    opponent_connected = True

    if mode == "Против ИИ":
        board = st.session_state.board
        human_color = st.session_state.human_color
        game_started = st.session_state.started
        if game_started and not board.is_game_over(claim_draw=True) and board.turn != human_color:
            with st.spinner("ИИ обдумывает ход..."):
                ai_move = choose_move(board, st.session_state.search_depth)
            if ai_move is not None:
                board.push(ai_move)
                st.session_state.selected_square = None
            st.rerun()
    elif not room_code:
        st.markdown('<div class="eyebrow">ПАРТИЯ С ДРУГОМ</div>', unsafe_allow_html=True)
        st.title("Шахматы")
        st.info("Создайте комнату или введите код друга в боковой панели.")
        return
    else:
        snapshot = room_manager.get_snapshot(room_code, st.session_state.player_id)
        if snapshot is None:
            st.markdown('<div class="eyebrow">ПАРТИЯ С ДРУГОМ</div>', unsafe_allow_html=True)
            st.title("Шахматы")
            st.error("Комната не найдена или сброшена. Создайте новую комнату.")
            return
        board = snapshot["board"]
        human_color = snapshot["color"]
        opponent_connected = snapshot["opponent_connected"]
        game_started = opponent_connected

    game_over = board.is_game_over(claim_draw=True)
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

    left, right = st.columns([1.35, 1], gap="large")
    with left:
        st.markdown('<div class="board-label">ДОСКА</div>', unsafe_allow_html=True)
        selected = st.session_state.selected_square
        legal_targets = {
            move.to_square for move in board.legal_moves
            if selected is not None and move.from_square == selected
        }
        last_move = board.move_stack[-1] if board.move_stack else None
        square_css = []
        for square in chess.SQUARES:
            file_index = chess.square_file(square)
            rank_index = chess.square_rank(square)
            background = "#dce7dc" if (file_index + rank_index) % 2 else "#526e5d"
            if last_move and square in (last_move.from_square, last_move.to_square):
                background = "#dfb86e" if (file_index + rank_index) % 2 else "#a88743"
            if square in legal_targets:
                background = "#abc79e" if (file_index + rank_index) % 2 else "#789b70"
            if square == selected:
                background = "#e68d6d"
            piece = board.piece_at(square)
            image = "none"
            if piece:
                color_code = "w" if piece.color == chess.WHITE else "b"
                piece_code = color_code + piece.symbol().upper()
                image = (
                    'url("https://raw.githubusercontent.com/lichess-org/lila/master/'
                    f'public/piece/cburnett/{piece_code}.svg")'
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
                    label = piece.symbol() if piece else " "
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
                                move = next(
                                    (item for item in candidates if item.promotion == chess.QUEEN),
                                    candidates[0],
                                )
                                if mode == "Против ИИ":
                                    board.push(move)
                                else:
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

    with right:
        st.markdown('<div class="board-label">ПАРТИЯ</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="status-line">{html.escape(status_text)}</div>', unsafe_allow_html=True)
        if mode == "Против ИИ" and st.button(
            "Отменить ход", disabled=not board.move_stack, use_container_width=True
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


render_game()
