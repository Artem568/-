import secrets
import threading
import time

import chess
import streamlit as st


ROOM_TTL_SECONDS = 3 * 60 * 60
ROOM_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


class RoomManager:
    def __init__(self) -> None:
        self._rooms = {}
        self._lock = threading.RLock()

    def create_room(self, player_id: str, account_id: int | None = None) -> str:
        now = time.time()
        with self._lock:
            self._rooms = {
                code: room
                for code, room in self._rooms.items()
                if now - room["updated_at"] < ROOM_TTL_SECONDS
            }
            while True:
                code = "".join(secrets.choice(ROOM_CODE_ALPHABET) for _ in range(6))
                if code not in self._rooms:
                    break
            self._rooms[code] = {
                "id": secrets.token_urlsafe(18),
                "board": chess.Board(),
                "white": player_id,
                "white_account_id": account_id,
                "black": None,
                "black_account_id": None,
                "updated_at": now,
            }
            return code

    def join_room(
        self, code: str, player_id: str, account_id: int | None = None
    ) -> tuple[bool, str]:
        normalized_code = code.strip().upper()
        with self._lock:
            room = self._rooms.get(normalized_code)
            if room is None:
                return False, "Комната не найдена или уже закрыта."
            if room["white"] == player_id or room["black"] == player_id:
                return True, "Вы уже в этой партии."
            if room["black"] is not None:
                return False, "В этой партии уже есть два игрока."
            room["black"] = player_id
            room["black_account_id"] = account_id
            room["updated_at"] = time.time()
            return True, "Вы вошли в комнату за черных."

    def get_snapshot(self, code: str, player_id: str) -> dict | None:
        with self._lock:
            room = self._rooms.get(code.strip().upper())
            if room is None or player_id not in (room["white"], room["black"]):
                return None
            room["updated_at"] = time.time()
            return {
                "id": room["id"],
                "board": room["board"].copy(stack=True),
                "color": chess.WHITE if room["white"] == player_id else chess.BLACK,
                "opponent_connected": room["white"] is not None and room["black"] is not None,
                "white_account_id": room["white_account_id"],
                "black_account_id": room["black_account_id"],
            }

    def play_move(self, code: str, player_id: str, move_uci: str) -> bool:
        with self._lock:
            room = self._rooms.get(code.strip().upper())
            if room is None or room["black"] is None:
                return False
            color = chess.WHITE if room["white"] == player_id else chess.BLACK
            if player_id not in (room["white"], room["black"]):
                return False
            board = room["board"]
            if board.turn != color or board.is_game_over(claim_draw=True):
                return False
            try:
                move = chess.Move.from_uci(move_uci)
            except ValueError:
                return False
            if move not in board.legal_moves:
                return False
            board.push(move)
            room["updated_at"] = time.time()
            return True


@st.cache_resource
def get_room_manager() -> RoomManager:
    return RoomManager()