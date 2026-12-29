import hashlib
import json
import os
import secrets
import sqlite3
import tempfile
import threading
import unicodedata
from contextlib import contextmanager
from contextlib import closing
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

import fcntl


PASSWORD_ITERATIONS = 600_000
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128
USERNAME_MIN_LENGTH = 3
USERNAME_MAX_LENGTH = 24
_DUMMY_SALT = b"chess-account-dummy-salt"
_DUMMY_DIGEST = hashlib.pbkdf2_hmac(
    "sha256", b"invalid-password", _DUMMY_SALT, PASSWORD_ITERATIONS
)


class DuplicateUsernameError(ValueError):
    pass


class AccountStore:
    def __init__(self, database_path: str | Path) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 15000")
        return connection

    def _initialize(self) -> None:
        with closing(self._connect()) as connection, connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY,
                    username TEXT NOT NULL,
                    username_key TEXT NOT NULL UNIQUE,
                    password_salt BLOB NOT NULL,
                    password_hash BLOB NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS games (
                    id INTEGER PRIMARY KEY,
                    external_id TEXT NOT NULL UNIQUE,
                    mode TEXT NOT NULL CHECK (mode IN ('ai', 'online')),
                    white_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                    black_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                    winner_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                    result TEXT NOT NULL CHECK (result IN ('1-0', '0-1', '1/2-1/2')),
                    pgn TEXT NOT NULL,
                    played_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS games_white_user_idx ON games(white_user_id);
                CREATE INDEX IF NOT EXISTS games_black_user_idx ON games(black_user_id);
                """
            )

    @staticmethod
    def _normalize_username(username: str) -> tuple[str, str]:
        display_name = unicodedata.normalize("NFC", username.strip())
        if not USERNAME_MIN_LENGTH <= len(display_name) <= USERNAME_MAX_LENGTH:
            raise ValueError("Логин должен содержать от 3 до 24 символов.")
        if any(not (character.isalnum() or character == "_") for character in display_name):
            raise ValueError("В логине разрешены только буквы, цифры и символ подчеркивания.")
        return display_name, display_name.casefold()

    @staticmethod
    def _password_digest(password: str, salt: bytes) -> bytes:
        return hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS
        )

    def create_account(self, username: str, password: str) -> dict[str, Any]:
        display_name, username_key = self._normalize_username(username)
        if not PASSWORD_MIN_LENGTH <= len(password) <= PASSWORD_MAX_LENGTH:
            raise ValueError("Пароль должен содержать от 8 до 128 символов.")

        salt = secrets.token_bytes(16)
        password_hash = self._password_digest(password, salt)
        created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        try:
            with closing(self._connect()) as connection, connection:
                cursor = connection.execute(
                    """
                    INSERT INTO users (username, username_key, password_salt, password_hash, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (display_name, username_key, salt, password_hash, created_at),
                )
                user_id = cursor.lastrowid
                if user_id is None:
                    raise sqlite3.DatabaseError("Account row was created without an identifier.")
                row = connection.execute(
                    "SELECT id, username, created_at FROM users WHERE id = ?",
                    (user_id,),
                ).fetchone()
                if row is None:
                    raise sqlite3.DatabaseError("Created account could not be loaded.")
                return dict(row)
        except sqlite3.IntegrityError as error:
            if "users.username_key" in str(error):
                raise DuplicateUsernameError("Этот логин уже занят.") from error
            raise

    def authenticate(self, username: str, password: str) -> dict[str, Any] | None:
        _, username_key = self._normalize_username(username)
        if len(password) > PASSWORD_MAX_LENGTH:
            return None
        with closing(self._connect()) as connection:
            row = connection.execute(
                """
                SELECT id, username, created_at, password_salt, password_hash
                FROM users WHERE username_key = ?
                """,
                (username_key,),
            ).fetchone()

        salt = bytes(row["password_salt"]) if row else _DUMMY_SALT
        expected = bytes(row["password_hash"]) if row else _DUMMY_DIGEST
        actual = self._password_digest(password, salt)
        if row is None or not secrets.compare_digest(actual, expected):
            return None
        return {"id": row["id"], "username": row["username"], "created_at": row["created_at"]}

    def get_account(self, user_id: int) -> dict[str, Any] | None:
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT id, username, created_at FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
        return dict(row) if row else None

    def save_game(
        self,
        external_id: str,
        mode: str,
        white_user_id: int | None,
        black_user_id: int | None,
        winner_user_id: int | None,
        result: str,
        pgn: str,
    ) -> bool:
        if mode not in {"ai", "online"}:
            raise ValueError("Unsupported game mode.")
        if result not in {"1-0", "0-1", "1/2-1/2"}:
            raise ValueError("Unsupported game result.")
        with closing(self._connect()) as connection, connection:
            cursor = connection.execute(
                """
                INSERT INTO games (
                    external_id, mode, white_user_id, black_user_id,
                    winner_user_id, result, pgn, played_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(external_id) DO NOTHING
                """,
                (
                    external_id,
                    mode,
                    white_user_id,
                    black_user_id,
                    winner_user_id,
                    result,
                    pgn,
                    datetime.now(timezone.utc).isoformat(timespec="seconds"),
                ),
            )
            return cursor.rowcount == 1

    def get_profile_stats(self, user_id: int) -> dict[str, int]:
        with closing(self._connect()) as connection:
            row = connection.execute(
                """
                SELECT
                    COUNT(*) AS games,
                    SUM(CASE WHEN winner_user_id = ? THEN 1 ELSE 0 END) AS wins,
                    SUM(CASE WHEN result = '1/2-1/2' THEN 1 ELSE 0 END) AS draws
                FROM games
                WHERE white_user_id = ? OR black_user_id = ?
                """,
                (user_id, user_id, user_id),
            ).fetchone()
        games = int(row["games"])
        wins = int(row["wins"] or 0)
        draws = int(row["draws"] or 0)
        return {"games": games, "wins": wins, "draws": draws, "losses": games - wins - draws}

    def get_recent_games(self, user_id: int, limit: int = 10) -> list[dict[str, Any]]:
        if not 1 <= limit <= 100:
            raise ValueError("History limit must be between 1 and 100.")
        with closing(self._connect()) as connection:
            rows = connection.execute(
                """
                SELECT
                    games.mode,
                    games.result,
                    games.pgn,
                    games.played_at,
                    CASE
                        WHEN games.white_user_id = ? THEN black.username
                        ELSE white.username
                    END AS opponent,
                    CASE
                        WHEN games.winner_user_id = ? THEN 'Победа'
                        WHEN games.result = '1/2-1/2' THEN 'Ничья'
                        ELSE 'Поражение'
                    END AS outcome
                FROM games
                LEFT JOIN users AS white ON white.id = games.white_user_id
                LEFT JOIN users AS black ON black.id = games.black_user_id
                WHERE games.white_user_id = ? OR games.black_user_id = ?
                ORDER BY games.played_at DESC, games.id DESC
                LIMIT ?
                """,
                (user_id, user_id, user_id, user_id, limit),
            ).fetchall()
        return [dict(row) for row in rows]


class JsonAccountStore:
    def __init__(self, data_path: str | Path) -> None:
        self.data_path = Path(data_path)
        self.data_path.parent.mkdir(parents=True, exist_ok=True)
        self.lock_path = self.data_path.with_suffix(self.data_path.suffix + ".lock")
        self._thread_lock = threading.RLock()
        with self._locked_data() as data:
            self._write(data)

    @contextmanager
    def _locked_data(self):
        with self._thread_lock:
            with self.lock_path.open("a+b") as lock_file:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
                try:
                    if self.data_path.exists():
                        try:
                            data = json.loads(self.data_path.read_text(encoding="utf-8"))
                        except (json.JSONDecodeError, UnicodeDecodeError) as error:
                            raise ValueError(f"Account data file is invalid: {self.data_path}") from error
                    else:
                        data = {"next_user_id": 1, "next_game_id": 1, "users": [], "games": []}
                    if (
                        not isinstance(data, dict)
                        or not isinstance(data.get("users"), list)
                        or not isinstance(data.get("games"), list)
                    ):
                        raise ValueError(f"Account data file has an unsupported structure: {self.data_path}")
                    yield data
                finally:
                    fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)

    def _write(self, data: dict[str, Any]) -> None:
        file_descriptor, temporary_path = tempfile.mkstemp(
            prefix=f".{self.data_path.name}.",
            suffix=".tmp",
            dir=self.data_path.parent,
        )
        try:
            with os.fdopen(file_descriptor, "w", encoding="utf-8") as temporary_file:
                json.dump(data, temporary_file, ensure_ascii=False, separators=(",", ":"))
                temporary_file.flush()
                os.fsync(temporary_file.fileno())
            os.replace(temporary_path, self.data_path)
        except BaseException:
            try:
                os.unlink(temporary_path)
            except FileNotFoundError:
                pass
            raise

    def import_sqlite(self, database_path: str | Path) -> bool:
        source_path = Path(database_path)
        if not source_path.exists():
            return False
        with closing(sqlite3.connect(source_path)) as connection:
            connection.row_factory = sqlite3.Row
            tables = {
                row["name"]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }
            if not {"users", "games"}.issubset(tables):
                return False
            users = [
                {
                    "id": row["id"],
                    "username": row["username"],
                    "username_key": row["username_key"],
                    "password_salt": bytes(row["password_salt"]).hex(),
                    "password_hash": bytes(row["password_hash"]).hex(),
                    "created_at": row["created_at"],
                }
                for row in connection.execute(
                    """
                    SELECT id, username, username_key, password_salt, password_hash, created_at
                    FROM users ORDER BY id
                    """
                )
            ]
            games = [
                dict(row)
                for row in connection.execute(
                    """
                    SELECT id, external_id, mode, white_user_id, black_user_id,
                           winner_user_id, result, pgn, played_at
                    FROM games ORDER BY id
                    """
                )
            ]
        if not users and not games:
            return False

        with self._locked_data() as data:
            if data["users"] or data["games"]:
                return False
            data["users"] = users
            data["games"] = games
            data["next_user_id"] = max((user["id"] for user in users), default=0) + 1
            data["next_game_id"] = max((game["id"] for game in games), default=0) + 1
            self._write(data)
        return True

    @staticmethod
    def _public_user(user: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": user["id"],
            "username": user["username"],
            "created_at": user["created_at"],
        }

    def create_account(self, username: str, password: str) -> dict[str, Any]:
        display_name, username_key = AccountStore._normalize_username(username)
        if not PASSWORD_MIN_LENGTH <= len(password) <= PASSWORD_MAX_LENGTH:
            raise ValueError("Пароль должен содержать от 8 до 128 символов.")
        salt = secrets.token_bytes(16)
        password_hash = AccountStore._password_digest(password, salt)
        with self._locked_data() as data:
            if any(user["username_key"] == username_key for user in data["users"]):
                raise DuplicateUsernameError("Этот логин уже занят.")
            user = {
                "id": data.get("next_user_id", 1),
                "username": display_name,
                "username_key": username_key,
                "password_salt": salt.hex(),
                "password_hash": password_hash.hex(),
                "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
            data["users"].append(user)
            data["next_user_id"] = user["id"] + 1
            public_user = self._public_user(user)
            self._write(data)
            return public_user

    def authenticate(self, username: str, password: str) -> dict[str, Any] | None:
        _, username_key = AccountStore._normalize_username(username)
        if len(password) > PASSWORD_MAX_LENGTH:
            return None
        with self._locked_data() as data:
            user = next(
                (item for item in data["users"] if item["username_key"] == username_key),
                None,
            )
            salt = bytes.fromhex(user["password_salt"]) if user else _DUMMY_SALT
            expected = bytes.fromhex(user["password_hash"]) if user else _DUMMY_DIGEST
            actual = AccountStore._password_digest(password, salt)
            if user is None or not secrets.compare_digest(actual, expected):
                return None
            return self._public_user(user)

    def get_account(self, user_id: int) -> dict[str, Any] | None:
        with self._locked_data() as data:
            user = next((item for item in data["users"] if item["id"] == user_id), None)
            return self._public_user(user) if user else None

    def save_game(
        self,
        external_id: str,
        mode: str,
        white_user_id: int | None,
        black_user_id: int | None,
        winner_user_id: int | None,
        result: str,
        pgn: str,
    ) -> bool:
        if mode not in {"ai", "online"}:
            raise ValueError("Unsupported game mode.")
        if result not in {"1-0", "0-1", "1/2-1/2"}:
            raise ValueError("Unsupported game result.")
        with self._locked_data() as data:
            if any(game["external_id"] == external_id for game in data["games"]):
                return False
            game = {
                "id": data.get("next_game_id", 1),
                "external_id": external_id,
                "mode": mode,
                "white_user_id": white_user_id,
                "black_user_id": black_user_id,
                "winner_user_id": winner_user_id,
                "result": result,
                "pgn": pgn,
                "played_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
            data["games"].append(game)
            data["next_game_id"] = game["id"] + 1
            self._write(data)
            return True

    def get_profile_stats(self, user_id: int) -> dict[str, int]:
        with self._locked_data() as data:
            games = [
                game for game in data["games"]
                if user_id in (game["white_user_id"], game["black_user_id"])
            ]
        wins = sum(game["winner_user_id"] == user_id for game in games)
        draws = sum(game["result"] == "1/2-1/2" for game in games)
        return {
            "games": len(games),
            "wins": wins,
            "draws": draws,
            "losses": len(games) - wins - draws,
        }

    def get_recent_games(self, user_id: int, limit: int = 10) -> list[dict[str, Any]]:
        if not 1 <= limit <= 100:
            raise ValueError("History limit must be between 1 and 100.")
        with self._locked_data() as data:
            users = {user["id"]: user for user in data["users"]}
            games = [
                dict(game) for game in data["games"]
                if user_id in (game["white_user_id"], game["black_user_id"])
            ]
        games.sort(key=lambda game: (game["played_at"], game["id"]), reverse=True)
        for game in games[:limit]:
            is_white = game["white_user_id"] == user_id
            opponent_id = game["black_user_id"] if is_white else game["white_user_id"]
            opponent = users.get(opponent_id)
            game["opponent"] = opponent["username"] if opponent else None
            if game["winner_user_id"] == user_id:
                game["outcome"] = "Победа"
            elif game["result"] == "1/2-1/2":
                game["outcome"] = "Ничья"
            else:
                game["outcome"] = "Поражение"
        return games[:limit]


@lru_cache(maxsize=4)
def get_account_store(database_path: str | None = None) -> AccountStore | JsonAccountStore:
    configured_path = database_path or os.environ.get("CHESS_DATABASE_PATH")
    default_path = Path(__file__).parent / "data" / "chess.json"
    path = Path(configured_path) if configured_path else default_path
    if path.suffix.lower() == ".json":
        legacy_path = Path(__file__).parent / "data" / "chess.sqlite3"
        should_migrate = configured_path is None and path == default_path and not path.exists()
        json_store = JsonAccountStore(path.resolve())
        if should_migrate and legacy_path.exists():
            json_store.import_sqlite(legacy_path)
        return json_store
    return AccountStore(path.resolve())
