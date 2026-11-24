#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pickle_opponents.py — выдаёт случайного онлайн-бота соперника для Пикла.

Пул: /api/bot/online (все боты lichess в сети), фильтр по blitz-рейтингу,
исключение себя и вчерашнего соперника. Fallback — семейство maia.

Использование: pickle_opponents.py [исключить_юзеров_через_запятую]
Вывод: одно имя в stdout.
"""
import json
import random
import sys
import urllib.request
from pathlib import Path

STATE = Path(__file__).parent / "state"
LAST = STATE / "last_opp.txt"
RATING_LO, RATING_HI = 1300, 2500
FALLBACK = ["maia1", "maia5", "maia9"]


def pick(exclude_csv: str = "") -> str:
    """Случайный онлайн-бот; exclude_csv — имена через запятую."""
    exclude = {x.lower() for x in exclude_csv.split(",") if x}
    exclude.add("berrycow2")
    if LAST.exists():
        exclude.add(LAST.read_text().strip().lower())
    try:
        req = urllib.request.Request("https://lichess.org/api/bot/online?nb=300")
        with urllib.request.urlopen(req, timeout=20) as r:
            users = [json.loads(l) for l in r if l.strip()]
    except Exception:
        users = []
    cands = []
    for u in users:
        name = u.get("username", "")
        if not name or name.lower() in exclude:
            continue
        blitz = u.get("perfs", {}).get("blitz", {}).get("rating")
        if blitz and RATING_LO <= blitz <= RATING_HI:
            cands.append((name, blitz))
    if not cands:
        cands = [(n, 0) for n in FALLBACK if n.lower() not in exclude]
    name = random.choice(cands)[0]
    STATE.mkdir(exist_ok=True)
    LAST.write_text(name)
    return name


def main():
    print(pick(sys.argv[1] if len(sys.argv) > 1 else ""))


if __name__ == "__main__":
    main()
