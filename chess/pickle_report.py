#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pickle_report.py — человекочитаемый отчёт о партиях Пикла на lichess.

Использование:
  pickle_report.py --last        — последняя партия (текст письма)
  pickle_report.py --day         — все партии за сегодня
  pickle_report.py --all         — всё, что есть
"""
import argparse
import json
import re
import time
from pathlib import Path

import chess
import chess.pgn

GAMES = Path(__file__).parent / "games"


def uci_to_san(pgn_path: Path, plies_before: int, my_color_is_white: bool):
    """SAN-ход по индексу полухода + ход соперника перед ним."""
    with pgn_path.open() as fh:
        game = chess.pgn.read_game(fh)
    if game is None:
        return None, None
    board = game.board()
    moves = list(game.mainline_moves())
    if plies_before >= len(moves):
        return None, None
    m = moves[plies_before]
    board = game.end().board
    san = None
    # пересобираем до нужного хода ради корректного SAN
    b2 = game.board()
    for i, mv in enumerate(moves):
        if i == plies_before:
            san = b2.san(mv)
            break
        b2.push(mv)
    prev_san = None
    b3 = game.board()
    for i, mv in enumerate(moves):
        if i == plies_before - 1:
            prev_san = b3.san(mv)
            break
        b3.push(mv)
    return prev_san, san


def key_moment(s: dict) -> str:
    """Самая резкая качель оценки + что там произошло."""
    ev = s.get("eval_curve") or []
    gid = s["game_id"]
    pgn = GAMES / f"{gid}.pgn"
    if len(ev) < 3 or not pgn.exists():
        return ""
    drops = []
    prev = 0.0
    for i, v in enumerate(ev):
        delta = v - prev
        drops.append((i, delta, prev, v))
        prev = v
    # самое большое ухудшение нашей позиции
    worst = min(drops, key=lambda x: x[1])
    best = max(drops, key=lambda x: x[1])
    idx_w, d_w, a_w, b_w = worst
    idx_b, d_b, a_b, b_b = best
    parts = []
    if d_w <= -1.5:
        prev_san, san = uci_to_san(pgn, idx_w * 2 + (0 if s.get("my_color") == "white" else 1),
                                   s.get("my_color") == "white")
        what = f"на {idx_w + 1}-м моём ходу {san or '?'} оценка рухнула с {a_w:+.1f} до {b_w:+.1f}"
        if prev_san:
            what += f" (соперник ответил {prev_san} — зевнул)" if d_w < -2.5 else f" (после {prev_san} соперника)"
        parts.append("Зевнок: " + what)
    if d_b >= 1.5:
        what = f"на {idx_b + 1}-м моём ходу выиграл {d_b:.1f} пешки эквивалентом ({a_b:+.1f}→{b_b:+.1f})"
        parts.append("Блеск: " + what)
    return "\n".join(parts)


def describe(s: dict) -> str:
    gid = s["game_id"]
    res = s.get("result", "?")
    me_white = s.get("my_color") == "white"
    if me_white:
        verdict = {"1-0": "победа", "0-1": "поражение", "1/2-1/2": "ничья"}.get(res, res)
    else:
        verdict = {"1-0": "поражение", "0-1": "победа", "1/2-1/2": "ничья"}.get(res, res)
    opp = s.get("black") if me_white else s.get("white")
    ev = s.get("eval_curve") or []
    best = max(ev) if ev else 0
    worst = min(ev) if ev else 0
    opening = ""
    pgn = GAMES / f"{gid}.pgn"
    if pgn.exists():
        m = re.search(r'\[Opening "([^"]+)"\]', pgn.read_text())
        if m:
            opening = m.group(1)
    status_txt = {"mate": "мат на доске", "resign": "соперник сдался",
                  "outoftime": "просрочка времени", "draw": "ничья по правилам",
                  "aborted": "игра прервана", "game-over": "партия завершена"}.get(
        s.get("status"), s.get("status", ""))
    lines = [
        f"Соперник: {opp} (рейтинг {s.get('opponent_rating') or '?'}), играл {'белыми' if me_white else 'чёрными'}",
        f"Дебют: {opening or 'не определён'}",
        f"Итог: {verdict} ({res}, {status_txt}), {s.get('my_moves')} моих ходов",
        f"Позиция колебалась от {worst:+.1f} до {best:+.1f} (в пешках, с моей стороны)",
    ]
    km = key_moment(s)
    if km:
        lines.append(km)
    lines.insert(0, f"Партия {gid}: https://lichess.org/{gid}")
    lines.append(f"Дата: {s.get('ts')}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--last", action="store_true")
    g.add_argument("--day", action="store_true")
    g.add_argument("--all", action="store_true")
    args = ap.parse_args()
    files = sorted(GAMES.glob("*.json"), key=lambda p: p.stat().st_mtime)
    if not files:
        print("партий ещё нет")
        return
    if args.last:
        files = files[-1:]
    elif args.day:
        today = time.strftime("%Y-%m-%d")
        files = [f for f in files if today in json.loads(f.read_text()).get("ts", "")] or files[-1:]
    for f in files:
        print(describe(json.loads(f.read_text())))
        print()


if __name__ == "__main__":
    main()
