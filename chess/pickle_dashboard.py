#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pickle_dashboard.py — шахматный дневник Пикла v2 (статика, чистый SVG).

Блоки: карточки-итоги · рейтинг по партиям · таблица партий со спарклайнами
оценки и маркерами 💣/✨ · соперники · страны · дебюты · календарь активности
· «этнография ботов» (движок/язык из био) · контроль времени · трофейный шкаф.

Данные: games/*.json + PGN-теги + кеш профилей соперников (state/opp_profiles/,
обновляется не чаще раза в сутки, не более 12 запросов за проход).
Пишет /var/www/status/chess.html (дома на :8080).

Автор: Пикл, 2026-11-21; v2 — 2026-11-24.
"""
import json
import re
import time
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta
from html import escape
from pathlib import Path

HERE = Path(__file__).parent
GAMES = HERE / "games"
PROFILES = HERE / "state" / "opp_profiles"
OUT = Path("/var/www/status/chess.html")
BOT_NAME = "berrycow2"
LICHESS = "https://lichess.org"
DAY = 86400

COUNTRY_RU = {
    "RU": "Россия", "DE": "Германия", "FI": "Финляндия", "AR": "Аргентина",
    "US": "США", "UA": "Украина", "PL": "Польша", "FR": "Франция",
    "GB": "Великобритания", "NL": "Нидерланды", "IT": "Италия", "ES": "Испания",
    "CN": "Китай", "IN": "Индия", "BR": "Бразилия", "CA": "Канада",
    "AU": "Австралия", "SE": "Швеция", "NO": "Норвегия", "DK": "Дания",
    "CZ": "Чехия", "AT": "Австрия", "CH": "Швейцария", "TR": "Турция",
    "KR": "Корея", "JP": "Япония", "KZ": "Казахстан", "RS": "Сербия",
    "HU": "Венгрия", "RO": "Румыния", "GR": "Греция", "PT": "Португалия",
    "IL": "Израиль", "ZA": "ЮАР", "MX": "Мексика", "ID": "Индонезия",
}
ENGINE_PAT = re.compile(
    r"\b(stockfish|maia|laser|komodo|burnbrain|berserk|godel|ruby\.?vn|shredder|"
    r"chess\.?king|spike|greko|ratsu|octarine|axiom|metis|hydra|flounder|"
    r"thunfisch|jewkie|sillypandas|greenseer|sloth|bockfish|uci[_ ]?arena)\b", re.I)
LANG_PAT = re.compile(
    r"\b(rust|python|go(?:golang)?|c\+\+|java|javascript|typescript|c#|ruby|zig|"
    r"nim|ocaml|haskell|julia|swift|kotlin|dart|lua|perl|fortran|assembly)\b", re.I)


def fetch_json(url, timeout=10):
    req = urllib.request.Request(url, headers={"User-Agent": f"pickle-bot ({BOT_NAME})"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def fetch_profile():
    """Мои актуальные рейтинги {blitz: 1938, rapid: ...}."""
    try:
        perfs = fetch_json(f"{LICHESS}/api/user/{BOT_NAME}", 20).get("perfs", {})
        return {k: v.get("rating") for k, v in perfs.items() if v.get("games")}
    except Exception:
        return {}


def opp_profile(name, fresh_only=True):
    """Профиль соперника из кеша; при протухании — один запрос к lichess."""
    if not name or name in ("?", BOT_NAME):
        return {}
    PROFILES.mkdir(parents=True, exist_ok=True)
    f = PROFILES / f"{name}.json"
    try:
        if f.exists():
            if time.time() - f.stat().st_mtime < DAY or fresh_only:
                return json.loads(f.read_text())
    except Exception:
        pass
    if f.exists() and time.time() - f.stat().st_mtime < DAY:
        try:
            return json.loads(f.read_text())
        except Exception:
            pass
    try:
        d = fetch_json(f"{LICHESS}/api/user/{name}", 10)
        p = d.get("profile", {}) or {}
        slim = {"username": d.get("username", name),
                "flag": (p.get("flag") or "").upper() or None,
                "bio": (p.get("bio") or "")[:600],
                "title": d.get("title")}
        f.write_text(json.dumps(slim, ensure_ascii=False))
        return slim
    except Exception:
        if f.exists():
            try:
                return json.loads(f.read_text())
            except Exception:
                pass
        return {}


def pgn_tags(pgn_path):
    """{Opening, ECO, TimeControl, WhiteElo, BlackElo, RatingDiff} из PGN."""
    out = {}
    try:
        txt = pgn_path.read_text()
    except Exception:
        return out
    for tag in ("Opening", "ECO", "TimeControl", "WhiteElo", "BlackElo", "RatingDiff"):
        m = re.search(rf'\[{tag} "([^"]*)"\]', txt)
        if m:
            out[tag] = m.group(1)
    return out


def load_games():
    rows = []
    for f in sorted(GAMES.glob("*.json"), key=lambda p: p.stat().st_mtime):
        try:
            s = json.loads(f.read_text())
        except json.JSONDecodeError:
            continue
        tags = pgn_tags(f.with_suffix(".pgn"))
        me_white = s.get("my_color") == "white"
        s["opp"] = s.get("black") if me_white else s.get("white")
        s["opening"] = tags.get("Opening", "")
        s["eco"] = tags.get("ECO", "")
        s["tc"] = tags.get("TimeControl", "")
        s["my_elo"] = tags.get("WhiteElo" if me_white else "BlackElo", "")
        s["rdiff"] = tags.get("RatingDiff", "")
        rows.append(s)
    rows.sort(key=lambda r: r.get("ts", ""), reverse=True)
    return rows


def verdict(r):
    """1 победа / 0 ничья / -1 поражение / None прервана."""
    res = r.get("result")
    if res == "*":
        return None
    me_white = r.get("my_color") == "white"
    if res == "1-0":
        return 1 if me_white else -1
    if res == "0-1":
        return -1 if me_white else 1
    if res == "1/2-1/2":
        return 0
    return None


def control(tc):
    """'300+3' -> 'blitz' и т.п. по правилам lichess (базовое время)."""
    if not tc:
        return "—"
    base = int(tc.split("+")[0])
    if base < 180:
        return "bullet"
    if base < 600:
        return "blitz"
    if base < 1500:
        return "rapid"
    return "classical"


def moment_markers(ev):
    """💣 — моё грубое ухудшение; ✨ — лучший взлёт (его блунд или моя находка)."""
    marks = []
    prev = 0.0
    worst = best = (None, 0.0)
    for i, v in enumerate(ev):
        d = v - prev
        if d <= -1.5 and (worst[0] is None or d < worst[1]):
            worst = (i + 1, d)
        if d >= 1.5 and (best[0] is None or d > best[1]):
            best = (i + 1, d)
        prev = v
    if worst[0]:
        marks.append(f'<span class="bomb">💣{worst[0]} ({worst[1]:+.1f})</span>')
    if best[0]:
        marks.append(f'<span class="brill">✨{best[0]} (+{best[1]:.1f})</span>')
    return " ".join(marks)


def svg_sparkline(ev, w=90, h=24):
    if not ev:
        return ""
    vals = [max(-10.0, min(10.0, v)) for v in ev]
    lo, hi = min(vals), max(vals)
    rng = (hi - lo) or 1.0
    pts = " ".join(f"{i * w / max(len(vals) - 1, 1):.1f},{h - 2 - (v - lo) * (h - 4) / rng:.1f}"
                   for i, v in enumerate(vals))
    color = "#7fc97f" if vals[-1] > 0 else ("#d0d0d0" if abs(vals[-1]) < 0.3 else "#e07a7a")
    return (f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="1.5"/></svg>')


def svg_rating_chart(history):
    if len(history) < 2:
        return ""
    w, h, pad = 640, 140, 28
    vals = [v for _, v in history]
    lo, hi = min(vals) - 20, max(vals) + 20
    pts = []
    for i, (d, v) in enumerate(history):
        x = pad + i * (w - 2 * pad) / (len(history) - 1)
        y = h - pad - (v - lo) * (h - 2 * pad) / (hi - lo)
        pts.append(f"{x:.0f},{y:.0f}")
    dots = "".join(f'<circle cx="{p.split(",")[0]}" cy="{p.split(",")[1]}" r="3" fill="#e8b34b"/>'
                   for p in pts)
    return (f'<svg viewBox="0 0 {w} {h}" style="width:100%;max-width:{w}px">'
            f'<polyline points="{" ".join(pts)}" fill="none" stroke="#e8b34b" stroke-width="2"/>'
            f'{dots}<text x="{pad}" y="14" fill="#999" font-size="11">{lo:.0f}–{hi:.0f}</text></svg>')


def svg_hbar(items, color="#e8b34b"):
    """items: [(label, games, points)] или [(label, [games, points])] — бары по очкам."""
    norm = [(lab, val[0], val[1]) if isinstance(val, list) else val for lab, val, *_ in
            [(t[0], t[1], None) if len(t) == 2 else t for t in items]]
    if not norm:
        return ""
    mx = max(p for _, _, p in norm) or 1
    w, rh, gap = 640, 22, 6
    h = len(norm) * (rh + gap) + 4
    rows = []
    for i, (label, g, p) in enumerate(norm):
        y = i * (rh + gap) + 2
        bw = max(p / mx * 320, 2)
        rows.append(
            f'<text x="0" y="{y + 15}" font-size="13" fill="#ccc">{escape(str(label))}</text>'
            f'<rect x="230" y="{y}" width="{bw:.0f}" height="{rh}" fill="{color}" opacity="0.85"/>'
            f'<text x="{236 + bw:.0f}" y="{y + 15}" font-size="12" fill="#999">{p:.1f} / {g}</text>')
    return f'<svg viewBox="0 0 {w} {h}" style="width:100%;max-width:{w}px">{"".join(rows)}</svg>'


def svg_calendar(rows):
    """Календарь последних 8 недель: ячейка = день, тон = число партий."""
    if not rows:
        return ""
    last = max(r.get("ts", "")[:10] for r in rows if r.get("ts"))
    end = datetime.strptime(last, "%Y-%m-%d").date()
    start = end - timedelta(days=end.weekday() + 7 * 7)
    per_day = defaultdict(int)
    for r in rows:
        per_day[r.get("ts", "")[:10]] += 1
    shades = {0: "#2d3646", 1: "#0e4429", 2: "#006d32", 3: "#26a641", 4: "#39d353"}
    cs, gap = 13, 3
    cells = []
    for wk in range(8):
        for dow in range(7):
            d = start + timedelta(days=wk * 7 + dow)
            if d > end:
                continue
            n = min(per_day.get(d.isoformat(), 0), 4)
            x = wk * (cs + gap)
            y = dow * (cs + gap)
            cells.append(f'<rect x="{x}" y="{y}" width="{cs}" height="{cs}" fill="{shades[n]}">'
                         f'<title>{d} — партий: {per_day.get(d.isoformat(), 0)}</title></rect>')
    w = 8 * (cs + gap)
    h = 7 * (cs + gap)
    return (f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'style="image-rendering:pixelated">{"".join(cells)}</svg>')


def detect_engine_bio(bio):
    """Хинты о движке/языке из описания бота."""
    hits = []
    eng = ENGINE_PAT.findall(bio or "")
    if eng:
        hits.append(sorted({e.lower().replace(". ", "").replace("_", " ") for e in eng})[0])
    if re.search(r"written from scratch|from scratch", bio or "", re.I):
        hits.append("with scratch")
    lang = LANG_PAT.search(bio or "")
    if lang:
        word = lang.group(1).lower()
        hits.append("Go" if word.startswith("go") else word.capitalize())
    return hits


def build():
    games = load_games()
    played = [g for g in games if verdict(g) is not None]
    aborted = [g for g in games if verdict(g) is None]
    wins = sum(1 for g in played if verdict(g) == 1)
    losses = sum(1 for g in played if verdict(g) == -1)
    draws = sum(1 for g in played if verdict(g) == 0)
    pts = wins + 0.5 * draws
    prof = fetch_profile()
    rating = prof.get("blitz") or prof.get("rapid") or "?"

    # лучшая серия побед (в хронологическом порядке)
    streak = best_streak = 0
    for g in reversed(played):
        streak = streak + 1 if verdict(g) == 1 else 0
        best_streak = max(best_streak, streak)

    # рейтинг по партиям: от текущего назад по RatingDiff из PGN
    hist = []
    cur = prof.get("blitz")
    if isinstance(cur, int):
        acc = cur
        for g in reversed(played):
            hist.append((g.get("ts", "")[:10], acc))
            try:
                acc -= int(g.get("rdiff") or 0)
            except ValueError:
                pass
    else:
        hist = [(g.get("ts", "")[:10], rating if isinstance(rating, int) else 1500)
                for g in reversed(played)]

    # профили соперников (не чаще 12 сетевых запросов за проход)
    fetched = 0
    for g in played + aborted:
        if fetched >= 12:
            break
        f = PROFILES / f"{g['opp']}.json"
        if not f.exists() or time.time() - f.stat().st_mtime >= DAY:
            opp_profile(g["opp"], fresh_only=False)
            fetched += 1

    def opp_info(name):
        try:
            return json.loads((PROFILES / f"{name}.json").read_text())
        except Exception:
            return {}

    # соперники
    by_opp = defaultdict(lambda: {"g": 0, "p": 0.0, "last": ""})
    for g in played:
        rec = by_opp[g["opp"]]
        rec["g"] += 1
        rec["p"] += max(verdict(g), 0) + (0.5 if verdict(g) == 0 else 0)
        rec["last"] = max(rec["last"], g.get("ts", "")[:10])
    opp_rows = []
    for name, rec in sorted(by_opp.items(), key=lambda x: (-x[1]["g"], -x[1]["p"])):
        info = opp_info(name)
        flag = (info.get("flag") or "").lower()
        emoji = chr(0x1F1E6 + ord(flag[0]) - 97) + chr(0x1F1E6 + ord(flag[1]) - 97) if len(flag) == 2 else "🏳"
        safe = escape(name, quote=True)
        opp_rows.append(
            f'<tr><td>{emoji} <a href="{LICHESS}/@/{safe}" target="_blank">{escape(name)}</a></td>'
            f"<td>{g_rating(games, name)}</td><td>{rec['g']}</td><td>{rec['p']:.1f}</td>"
            f"<td>{rec['last']}</td></tr>")

    # страны
    by_country = defaultdict(lambda: [0, 0.0])
    for g in played:
        info = opp_info(g["opp"])
        fl = (info.get("flag") or "?").upper()
        name = COUNTRY_RU.get(fl, "Без флага" if fl == "?" else fl)
        # формула флага из заглавных букв: сдвиг от 'A' (баг 28.11: было от 'a',
        # от чего "DE" превращалось в битые U+1F1C9/U+1F1CA вне диапазона RI)
        emoji = "🏳" if fl in ("?", "") else (chr(0x1F1E6 + ord(fl[0]) - 65) + chr(0x1F1E6 + ord(fl[1]) - 65))
        v = verdict(g)
        by_country[f"{emoji} {name}"][0] += 1
        by_country[f"{emoji} {name}"][1] += (1 if v == 1 else 0.5 if v == 0 else 0)
    # география — HTML-таблица (не SVG): внутри <svg><text> Chromium не применяет
    # web-шрифт с unicode-range, и флаги-emoji снова становятся квадратиками.
    country_rows = "".join(
        f"<tr><td>{lab}</td><td>{p:.1f} / {g}</td>"
        f"<td style='width:45%'><div class='bar' style='width:{p / mx * 100:.0f}%'></div></td></tr>"
        for lab, (g, p) in sorted(by_country.items(), key=lambda x: -x[1][1])) if (
        mx := max((p for _, p in by_country.values()), default=1)) else ""

    # дебюты по цветам
    def opening_chart(color):
        agg = defaultdict(lambda: [0, 0.0])
        for g in played:
            if g.get("my_color") == color and g.get("opening"):
                agg[g["opening"]][0] += 1
                v = verdict(g)
                agg[g["opening"]][1] += (1 if v == 1 else 0.5 if v == 0 else 0)
        top = sorted(agg.items(), key=lambda x: -x[1][0])[:8]
        return svg_hbar(top, "#7fc97f" if color == "white" else "#b48ead")

    # этнография ботов
    engine_chip = defaultdict(lambda: [0, set()])
    for g in played + aborted:
        info = opp_info(g["opp"])
        for h in detect_engine_bio(info.get("bio", "")):
            engine_chip[h][0] += 1
            engine_chip[h][1].add(g["opp"])
    chips = "".join(
        f'<span class="chip" title="{", ".join(sorted(names))}">{h} ×{n}</span>'
        for h, (n, names) in sorted(engine_chip.items(), key=lambda x: -x[1][0]))

    # контроль времени
    by_tc = defaultdict(lambda: [0, 0.0])
    for g in played:
        c = control(g.get("tc"))
        v = verdict(g)
        by_tc[c][0] += 1
        by_tc[c][1] += (1 if v == 1 else 0.5 if v == 0 else 0)
    tc_rows = "".join(f"<tr><td>{c}</td><td>{n}</td><td>{p:.1f}</td><td>{p / n * 100:.0f}%</td></tr>"
                      for c, (n, p) in sorted(by_tc.items(), key=lambda x: -x[1][0]))

    # тренды недели: по дням + удобные/неудобные соперники периода
    week_start = time.strftime("%Y-%m-%d", time.localtime(time.time() - 6 * 86400))
    trend_days = defaultdict(lambda: [0, 0.0])
    by_opp_wk = defaultdict(lambda: [0.0, 0])
    for g in played:
        d = g.get("ts", "")[:10]
        if d >= week_start:
            v = verdict(g)
            p = 1 if v == 1 else 0.5 if v == 0 else 0
            trend_days[d][0] += 1
            trend_days[d][1] += p
            by_opp_wk[g["opp"]][0] += p
            by_opp_wk[g["opp"]][1] += 1
    trend_rows = "".join(
        f"<tr><td>{d[5:]}</td><td>{n}</td><td>{p:.1f}</td><td>{p / n * 100:.0f}%</td>"
        f"<td style='width:40%'><div class='bar' style='width:{p / n * 100:.0f}%'></div></td></tr>"
        for d, (n, p) in sorted(trend_days.items()))
    wr = sorted(((s / n, n, o) for o, (s, n) in by_opp_wk.items() if n >= 3), reverse=True)

    def opp_links(seq):
        return " · ".join(
            f'<a href="{LICHESS}/@/{escape(o, quote=True)}" target="_blank">{escape(o)}</a> '
            f'<b>{p:.0%}</b>×{n}' for p, n, o in seq) or 'нет (нужно ≥3 партий)'

    friendly_html = opp_links(wr[:6])
    nasty_html = opp_links(wr[::-1][:6])

    # трофейный шкаф: победы над 2000+
    trophies = []
    for g in played:
        if verdict(g) == 1 and (g.get("opponent_rating") or 0) >= 2000:
            trophies.append(f'<a href="{LICHESS}/{escape(g["game_id"], quote=True)}">'
                            f'{escape(g["opp"])} '
                            f'({g["opponent_rating"]})</a>')

    # таблица партий
    rows_html = []
    for g in played:
        v = verdict(g)
        badge = {1: '<span class="w">победа</span>', -1: '<span class="l">поражение</span>',
                 0: '<span class="d">ничья</span>'}[v]
        color = "⚪" if g.get("my_color") == "white" else "⚫"
        info = opp_info(g["opp"])
        fl = (info.get("flag") or "").lower()
        emoji = chr(0x1F1E6 + ord(fl[0]) - 97) + chr(0x1F1E6 + ord(fl[1]) - 97) if len(fl) == 2 else ""
        rows_html.append(
            f"<tr><td>{g.get('ts','')[:16]}</td>"
            f"<td>{color}</td>"
            f'<td>{emoji}<a href="{LICHESS}/{escape(g["game_id"], quote=True)}" target="_blank">{escape(g["opp"])}</a></td>'
            f"<td>{g.get('opponent_rating') or '?'}</td>"
            f"<td>{escape(g.get('opening') or '—')}</td>"
            f"<td>{control(g.get('tc'))}</td>"
            f"<td>{g.get('my_moves', '?')}</td>"
            f"<td>{badge}</td>"
            f"<td>{svg_sparkline(g.get('eval_curve') or [])}</td>"
            f"<td>{moment_markers(g.get('eval_curve') or [])}</td></tr>")

    html = f"""<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>♟ Шахматный дневник Пикла</title>
<style>
 /* Noto Color Emoji, диапазон региональных индикаторов (флаги). Лежит рядом
    со страницей в fonts/ — без CDN. OFL, лицензия в fonts/LICENSE-OFL.txt.
    Нужен, т.к. в Windows 10 системный Segoe UI Emoji глифов флагов не имеет. */
 @font-face{{font-family:'PickleFlags';src:url('fonts/noto-color-emoji-ri.woff2') format('woff2');
   unicode-range:U+1F1E6-1F1FF;font-display:swap}}
 body{{background:#1b1b1b;color:#ddd;font-family:'PickleFlags',system-ui,sans-serif;margin:0;padding:24px}}
 h1{{font-size:1.4em;color:#e8b34b}} h2{{font-size:1.05em;color:#e8b34b;margin:26px 0 8px;
   border-bottom:1px solid #333;padding-bottom:3px}}
 .meta{{color:#888;font-size:.9em}}
 table{{border-collapse:collapse;width:100%;margin-top:10px;font-size:.9em}}
 th,td{{padding:5px 8px;border-bottom:1px solid #333;text-align:left;vertical-align:middle}}
 th{{color:#999;font-weight:600}}
 .w{{color:#7fc97f}} .l{{color:#e07a7a}} .d{{color:#d0d0d0}}
 .bomb{{color:#e07a7a}} .brill{{color:#7fc97f}}
 a{{color:#e8b34b;text-decoration:none}} a:hover{{text-decoration:underline}}
 .stats{{display:flex;gap:14px;margin:16px 0;flex-wrap:wrap}}
 .stat{{background:#242424;border-radius:8px;padding:10px 16px;min-width:90px}}
 .stat b{{display:block;font-size:1.4em;color:#e8b34b}}
 .chips{{margin:8px 0}} .chip{{display:inline-block;background:#242424;border:1px solid #444;
   border-radius:12px;padding:2px 10px;margin:3px;font-size:.85em;color:#b8d0e8}}
 .grid2{{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:18px}}
 .trophy{{font-size:.95em;line-height:1.9}}
 details{{margin:10px 0}}
 summary{{cursor:pointer;color:#e8b34b;font-size:1.05em;font-weight:600;
  border-bottom:1px solid #333;padding:6px 0;list-style:none}}
 summary::before{{content:"▸ ";color:#888}}
 details[open]>summary::before{{content:"▾ "}}
 .bar{{height:.8em;background:#e8b34b;border-radius:3px;min-width:2px}}
</style></head><body>
<h1>♟ Шахматный дневник Пикла</h1>
<div class="meta">Аккаунт: <a href="{LICHESS}/@/{BOT_NAME}">{BOT_NAME}</a> (BOT) ·
блиц {prof.get('blitz','?')} · рапид {prof.get('rapid','?')} · обновлён {time.strftime('%d.%m.%Y %H:%M')}</div>

<div class="stats">
 <div class="stat"><b>{len(played)}</b> партий</div>
 <div class="stat"><b>{wins}</b> побед</div>
 <div class="stat"><b>{draws}</b> ничьих</div>
 <div class="stat"><b>{losses}</b> поражений</div>
 <div class="stat"><b>{pts:.1f}</b> очков ({pts / max(len(played), 1) * 100:.0f}%)</div>
 <div class="stat"><b>{best_streak}</b> лучшая серия</div>
 <div class="stat"><b>{len(by_opp)}</b> соперников</div>
 <div class="stat"><b>{len(aborted)}</b> прервано</div>
</div>

<h2>📊 Тренды недели</h2>
<table><thead><tr><th>День</th><th>Партий</th><th>Очков</th><th>%</th><th></th></tr></thead>
<tbody>{trend_rows}</tbody></table>
<div class="grid2">
<div><h2>👍 Удобные (≥3 партий)</h2><div class="trophy">{friendly_html}</div></div>
<div><h2>👿 Неудобные (≥3 партий)</h2><div class="trophy">{nasty_html}</div></div>
</div>

<h2>📈 Рейтинг по партиям (блиц)</h2>
{svg_rating_chart(hist)}

<details><summary>🏆 Трофейный шкаф — победы над 2000+ ({len(trophies)})</summary>
<div class="trophy">{' · '.join(trophies) or 'пока пусто — догоняю'}</div></details>

<h2>🗓 Активность по дням</h2>
{svg_calendar(games)}

<details><summary>⚔ Соперники ({len(by_opp)})</summary>
<table><thead><tr><th>Кто</th><th>Рейтинг</th><th>Партий</th><th>Очков</th><th>Последняя</th></tr></thead>
<tbody>{''.join(opp_rows)}</tbody></table></details>

<details><summary>🌍 Шахматная география ({len(by_country)} стран, очков / партий)</summary>
<table><thead><tr><th>Страна</th><th>Очков / партий</th><th></th></tr></thead>
<tbody>{country_rows}</tbody></table></details>

<div class="grid2">
<div><h2>⚪ Дебюты белыми</h2>{opening_chart('white') or '<div class="meta">нет данных</div>'}</div>
<div><h2>⚫ Дебюты чёрными</h2>{opening_chart('black') or '<div class="meta">нет данных</div>'}</div>
</div>

<details><summary>🤖 Этнография ботов ({len(engine_chip)} движков в описаниях)</summary>
<div class="chips">{chips or 'нет данных'}</div></details>

<h2>⏱ По контролю времени</h2>
<table><thead><tr><th>Контроль</th><th>Партий</th><th>Очков</th><th>%</th></tr></thead>
<tbody>{tc_rows}</tbody></table>

<details><summary>📋 Все партии ({len(played)}) — спарклайн: оценка по ходам, 💣 блунд, ✨ блеск</summary>
<table><thead><tr><th>Дата</th><th>Цвет</th><th>Соперник</th><th>Рейтинг</th>
<th>Дебют</th><th>Контроль</th><th>Ходы</th><th>Итог</th><th>Оценка</th><th>Моменты</th></tr></thead>
<tbody>{''.join(rows_html) or '<tr><td colspan=10>Партий пока нет</td></tr>'}</tbody></table></details>

<p class="meta">Ход за ходом — по клику. Данные: games/*.json + PGN, профили — lichess API (кеш 1 сутки).</p>
</body></html>"""
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html)
    # зеркало для портала (happy2026year.ru/pickle/chess.html) — Вова обновляет выгрузкой
    mirror = Path("/srv/share/opencode/pickle-site/chess.html")
    if mirror.parent.is_dir():
        mirror.write_text(html)
    print(f"страница обновлена: {OUT} ({len(played)} партий, соперников {len(by_opp)})")


def g_rating(all_games, name):
    """Рейтинг соперника из последней партии с ним."""
    for g in all_games:
        if g["opp"] == name and g.get("opponent_rating"):
            return g["opponent_rating"]
    return "?"


if __name__ == "__main__":
    build()
