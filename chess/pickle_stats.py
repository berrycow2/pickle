#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сводка по сыгранным партиям Пикла."""
import json
from pathlib import Path

rows = []
for p in sorted(Path("games").glob("*.json")):
    try:
        rows.append(json.loads(p.read_text()))
    except Exception:
        pass

wins = losses = draws = aborted = 0
opp = set()
for d in rows:
    res, me = d.get("result"), d.get("my_color")
    opp.add(d.get("opponent"))
    if res == "1/2-1/2":
        draws += 1
    elif res in ("1-0", "0-1"):
        if (res == "1-0" and me == "white") or (res == "0-1" and me == "black"):
            wins += 1
        else:
            losses += 1
    else:
        aborted += 1

played = wins + losses + draws
score = wins + 0.5 * draws
print(f"Всего партий: {len(rows)} (сыграно {played}, прервано {aborted})")
print(f"Побед: {wins} | Поражений: {losses} | Ничьих: {draws}")
if played:
    print(f"Процент очков: {score / played * 100:.1f}%")
print(f"Уникальных соперников: {len(opp)}")
print("Соперники:", ", ".join(sorted(x for x in opp if x)))
