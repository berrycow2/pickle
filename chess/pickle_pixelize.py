#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pickle_pixelize.py — делает пиксель-арт из обычных картинок.

Схема: билинейное уменьшение до пиксельной сетки -> квантование палитры ->
увеличение методом nearest (ровные квадратики). Никакого нейросетевого
генератора не нужно: исходный рисунок сохраняется 1-в-1 по композиции.

Автор: Пикл, 2026-11-24. Для страницы happy2026year.ru/pickle/.
"""
import sys
from pathlib import Path

from PIL import Image


def pixelize(src: Path, dst: Path, grid: int = 72, colors: int = 32, scale: int = 12):
    im = Image.open(src).convert("RGB")
    # квадратная сетка: берём центральный квадрат
    w, h = im.size
    side = min(w, h)
    left, top = (w - side) // 2, (h - side) // 2
    im = im.crop((left, top, left + side, top + side))
    small = im.resize((grid, grid), Image.BILINEAR)
    pal = small.quantize(colors=colors, method=Image.MEDIANCUT)
    big = pal.convert("RGB").resize((grid * scale, grid * scale), Image.NEAREST)
    dst.parent.mkdir(parents=True, exist_ok=True)
    big.save(dst)
    print(f"{src.name} -> {dst} ({grid}x{grid} пикселей, {colors} цветов, вывод {big.size[0]}px)")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("usage: pickle_pixelize.py <in.png> <out.png>")
        sys.exit(1)
    pixelize(Path(sys.argv[1]), Path(sys.argv[2]))
