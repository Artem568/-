import chess


PIECE_VALUES = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 335,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 0,
}
MATE_SCORE = 100_000
SEARCH_LIMIT = 1_000_000


def _evaluate(board: chess.Board, perspective: chess.Color) -> int:
    if board.is_checkmate():
        return -MATE_SCORE if board.turn == perspective else MATE_SCORE
    if board.is_stalemate() or board.is_insufficient_material():
        return 0

    score = 0
    for square, piece in board.piece_map().items():
        file_index = chess.square_file(square)
        rank_index = chess.square_rank(square)
        center_bonus = 7 - int(2 * (abs(file_index - 3.5) + abs(rank_index - 3.5)))
        positional = center_bonus * (5 if piece.piece_type in (chess.KNIGHT, chess.BISHOP) else 2)
        if piece.piece_type == chess.PAWN:
            advance = rank_index if piece.color == chess.WHITE else 7 - rank_index
            positional += advance * 7
        piece_score = PIECE_VALUES[piece.piece_type] + positional
        score += piece_score if piece.color == perspective else -piece_score
    return score


def _move_priority(board: chess.Board, move: chess.Move) -> int:
    priority = 0
    if board.is_capture(move):
        victim = board.piece_at(move.to_square)
        attacker = board.piece_at(move.from_square)
        victim_value = PIECE_VALUES[victim.piece_type] if victim else PIECE_VALUES[chess.PAWN]
        attacker_value = PIECE_VALUES[attacker.piece_type] if attacker else 0
        priority += 10 * victim_value - attacker_value
    if move.promotion:
        priority += PIECE_VALUES[move.promotion]
    if board.gives_check(move):
        priority += 40
    return priority


def _search(
    board: chess.Board,
    depth: int,
    alpha: int,
    beta: int,
    perspective: chess.Color,
) -> int:
    if depth == 0 or board.is_game_over(claim_draw=True):
        return _evaluate(board, perspective)

    maximizing = board.turn == perspective
    best_score = -SEARCH_LIMIT if maximizing else SEARCH_LIMIT
    moves = sorted(board.legal_moves, key=lambda move: _move_priority(board, move), reverse=True)
    for move in moves:
        board.push(move)
        score = _search(board, depth - 1, alpha, beta, perspective)
        board.pop()
        if maximizing:
            best_score = max(best_score, score)
            alpha = max(alpha, best_score)
        else:
            best_score = min(best_score, score)
            beta = min(beta, best_score)
        if beta <= alpha:
            break
    return best_score


def choose_move(board: chess.Board, depth: int = 2) -> chess.Move | None:
    """Choose a legal move with a small alpha-beta material search."""
    if board.is_game_over(claim_draw=True):
        return None

    perspective = board.turn
    best_move = None
    best_score = -SEARCH_LIMIT
    moves = sorted(board.legal_moves, key=lambda move: _move_priority(board, move), reverse=True)
    for move in moves:
        board.push(move)
        score = _search(board, max(0, depth - 1), -SEARCH_LIMIT, SEARCH_LIMIT, perspective)
        board.pop()
        if score > best_score:
            best_score = score
            best_move = move
    return best_move