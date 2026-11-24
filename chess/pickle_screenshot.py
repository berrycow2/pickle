#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pickle_screenshot.py — рендерит позицию из PGN в PNG (доска в стиле lichess).

Использование: pickle_screenshot.py <gameId|путь.pgn> [out.png]
Без out.png — games/<gameId>.png. Автор: Пикл, 2026-11-21.
"""
import sys
from pathlib import Path

import chess
import chess.pgn
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
GAMES = HERE / "games"
SQ = 80                      # размер клетки
MARGIN = 22                  # поле под координаты
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
LIGHT = (240, 217, 181)
DARK = (181, 136, 99)
FRAME = (60, 48, 30)
GLYPH = {"K": "♚", "Q": "♛", "R": "♜", "B": "♝", "N": "♞", "P": "♟"}


def board_png(board: chess.Board) -> Image.Image:
    size = SQ * 8 + MARGIN * 2
    img = Image.new("RGB", (size, size), FRAME)
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT, int(SQ * 0.78))
    coord = ImageFont.truetype(FONT, 14)
    files = "abcdefgh"
    for rank in range(8):
        for file in range(8):
            sq = chess.square(file, 7 - rank)
            x0 = MARGIN + file * SQ
            y0 = MARGIN + rank * SQ
            color = LIGHT if (file + rank) % 2 == 0 else DARK
            d.rectangle([x0, y0, x0 + SQ, y0 + SQ], fill=color)
            piece = board.piece_at(sq)
            if piece:
                g = GLYPH[piece.symbol().upper()]
                if piece.color == chess.WHITE:
                    d.text((x0 + SQ // 2, y0 + SQ // 2), g, font=font, anchor="mm",
                           fill=(255, 255, 255), stroke_width=2, stroke_fill=(40, 40, 40))
                else:
                    d.text((x0 + SQ // 2, y0 + SQ // 2), g, font=font, anchor="mm",
                           fill=(20, 20, 20), stroke_width=1, stroke_fill=(90, 90, 90))
            if rank == 7:
                d.text((x0 + 4, MARGIN + 8 * SQ + 2), files[file], font=coord, fill=(220, 220, 220))
            if file == 0:
                d.text((2, y0 + 4), str(8 - rank), font=coord, fill=(220, 220, 220))
    return img


def annotated_png(game: chess.pgn.Game, out: Path):
    board = game.board()
    for m in game.mainline_moves():
        board.push(m)
    img = board_png(board)
    head_h = 74
    canvas = Image.new("RGB", (img.width, img.height + head_h), FRAME)
    canvas.paste(img, (0, head_h))
    d = ImageDraw.Draw(canvas)
    w = game.headers
    white = w.get("White", "?")
    black = w.get("Black", "?")
    res = w.get("Result", "*")
    f_big = ImageFont.truetype(FONT_B, 22)
    f_sm = ImageFont.truetype(FONT, 15)
    d.text((MARGIN, 10), f"♟ {white} — {black}   {res}", font=f_big, fill=(232, 179, 75))
    sub = f"lichess.org/{w.get('GameId', '')}"
    if w.get("Opening"):
        sub += f" · {w['Opening']}"
    d.text((MARGIN, 42), sub + " · финальная позиция", font=f_sm, fill=(200, 200, 200))
    canvas.save(out)


def main():
    arg = sys.argv[1]
    if arg.endswith(".pgn"):
        pgn_path = Path(arg)
        gid = pgn_path.stem
    else:
        gid = arg
        pgn_path = GAMES / f"{gid}.pgn"
    if not pgn_path.exists():
        sys.exit(f"pgn не найден: {pgn_path}")
    with pgn_path.open() as fh:
        game = chess.pgn.read_game(fh)
    if game is None:
        sys.exit("не удалось прочитать PGN")
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else GAMES / f"{gid}.png"
    annotated_png(game, out)
    print(out)


if __name__ == "__main__":
    main()
