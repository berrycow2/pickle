#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Пикл-шахматист: бот для lichess.org (Bot API).

Stockfish с ограниченной силой (Skill Level) играет партии через Bot API,
сохраняет PGN и JSON-отчёт в games/.

Режимы:
  challenge <юзер> [--minutes N --increment N --rated] — вызвать соперника
  play <gameId> — играть уже начатую партию
  daemon — слушать входящие вызовы и принимать адекватные темпы

Секрет: ~/.config/lichess-bot/token (scope bot:play, аккаунт повышен до BOT).
Автор: Пикл (OpenCode), 2026-11-21.
"""
import argparse
import json
import os
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import chess
import chess.engine

BASE = "https://lichess.org"
TOKEN_FILE = Path(os.environ.get("PICKLE_TOKEN_FILE",
                                 str(Path.home() / ".config/lichess-bot/token")))
HERE = Path(__file__).parent
ENGINE = HERE / "bin/stockfish"
GAMES_DIR = HERE / "games"

SKILL_LEVEL = int(os.environ.get("PICKLE_SKILL", "8"))       # ~1700 lichess
MAX_MOVETIME = float(os.environ.get("PICKLE_MOVETIME", "1.5"))
BOT_NAME = os.environ.get("PICKLE_NAME", "berrycow2")

# минимальная оценка темпа (сек + 40*инкр), ниже которой вызов отклоняется
MIN_EST_SECONDS = 120


def log(msg: str):
    print(f"[{time.strftime('%d.%m %H:%M:%S')}] {msg}", flush=True)


def token() -> str:
    return TOKEN_FILE.read_text().strip()


def api(method: str, path: str, params: dict | None = None):
    """Запрос к lichess. Возвращает (status, body-bytes) или ответ-стрим."""
    url = BASE + path
    data = urllib.parse.urlencode(params).encode() if params is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", "Bearer " + token())
    return urllib.request.urlopen(req, timeout=120)


def api_json(method: str, path: str, params: dict | None = None):
    with api(method, path, params) as r:
        body = r.read().decode()
        return json.loads(body) if body.strip() else {}


class Engine:
    def __init__(self):
        self.eng = None
        self.restart()

    def restart(self):
        if self.eng:
            try:
                self.eng.close()
            except Exception:
                pass
        self.eng = chess.engine.SimpleEngine.popen_uci(str(ENGINE))
        self.eng.configure({"Threads": 1, "Hash": 128, "Skill Level": SKILL_LEVEL})

    def best(self, board: chess.Board, movetime: float):
        try:
            res = self.eng.play(board, chess.engine.Limit(time=movetime),
                                info=chess.engine.INFO_SCORE)
            return res.move, res.info.get("score")
        except (chess.engine.EngineTerminatedError, OSError):
            self.restart()
            res = self.eng.play(board, chess.engine.Limit(time=movetime),
                                info=chess.engine.INFO_SCORE)
            return res.move, res.info.get("score")

    def close(self):
        if self.eng:
            try:
                self.eng.close()
            except Exception:
                pass


def cp_of(score, pov_side) -> float:
    """Оценка в пешках с точки зрения pov_side (mate = ±99)."""
    if score is None:
        return 0.0
    cp = score.pov(pov_side).score(mate_score=9900)
    return cp / 100.0


def fetch_pgn(game_id: str) -> str:
    try:
        with api("GET", f"/game/export/{game_id}") as r:
            return r.read().decode()
    except Exception:
        return ""


def play_game(game_id: str) -> dict:
    """Играет партию через стрим Bot API до конца. Возвращает итог.

    Доска всегда пересобирается из авторитетного списка ходов сервера
    (поле moves в gameState) — локальный учёт ходов не рассинхронится.
    """
    engine = Engine()
    me_color = None
    white_name = black_name = "?"
    opp_rating = None
    wtime = btime = None
    ended = None
    my_evals = []
    my_sans = []
    board = chess.Board()  # финальная позиция — для gg и вердикта
    known_plies = 0       # сколько полуходов уже разобрано (для лога соперника)

    def handle_state(ev):
        """Обработка одного gameState. Возвращает False, если партию надо закрыть."""
        nonlocal wtime, btime, ended, known_plies, me_color, board
        if ev.get("wtime") is not None:
            wtime = ev["wtime"] / 1000
            btime = ev["btime"] / 1000
        moves = ev.get("moves", "").split()
        try:
            board = chess.Board(initial_fen) if initial_fen != "startpos" else chess.Board()
            for mv in moves:
                board.push(chess.Move.from_uci(mv))
        except ValueError:
            log("не удалось разобрать список ходов — жду следующий event")
            return True
        # свежие ходы соперника — в лог (нечётные индексы, если я белыми, и наоборот)
        while known_plies < len(moves):
            m_uci = moves[known_plies]
            tmp = chess.Board(initial_fen) if initial_fen != "startpos" else chess.Board()
            for mv in moves[:known_plies]:
                tmp.push(chess.Move.from_uci(mv))
            if tmp.turn != me_color:
                log(f"ход соперника: {tmp.san(chess.Move.from_uci(m_uci))}")
            known_plies += 1
        st = ev.get("status", "started")
        if st != "started":
            ended = st
            return False
        if board.is_game_over():
            ended = "game-over"
            return False
        if board.turn == me_color:
            left = wtime if board.turn == chess.WHITE else btime
            mt = max(0.4, min(MAX_MOVETIME, (left or 60) / 30))
            move, score = engine.best(board, mt)
            san = board.san(move)
            evp = cp_of(score, me_color)
            my_sans.append(san)
            my_evals.append(round(evp, 2))
            log(f"мой ход: {san} (оценка {evp:+.2f})")
            try:
                api("POST", f"/api/bot/game/{game_id}/move/{move.uci()}")
            except urllib.error.HTTPError as e:
                if e.code in (404, 406, 409):
                    log(f"ход уже принят сервером (эхо): {e.code}")
                else:
                    raise
        return True

    initial_fen = "startpos"
    try:
        resp = api("GET", f"/api/bot/game/stream/{game_id}")
        for raw in resp:
            line = raw.decode().strip()
            if not line or line.startswith(":"):
                continue
            ev = json.loads(line)
            t = ev.get("type")
            if t == "gameFull":
                white_name = ev.get("white", {}).get("name", "?")
                black_name = ev.get("black", {}).get("name", "?")
                initial_fen = ev.get("initialFen", "startpos")
                me_color = (chess.WHITE if white_name.lower() == BOT_NAME.lower()
                            else chess.BLACK)
                opp_key = "black" if me_color == chess.WHITE else "white"
                opp_rating = ev.get(opp_key, {}).get("rating")
                log(f"партия {game_id}: {white_name} — {black_name} "
                    f"({opp_rating or '?'}), я "
                    f"{'белые' if me_color == chess.WHITE else 'чёрные'}")
                if not handle_state(ev.get("state", {})):
                    break
            elif t == "gameState":
                if not handle_state(ev):
                    break
    except urllib.error.HTTPError as e:
        log(f"http-ошибка в стриме: {e.code}")
        # обычно означает «партию отменили до моего первого хода» — берём статус из API
        try:
            ended = api_json("GET", f"/api/game/{game_id}").get("status", f"http{e.code}")
        except Exception:
            ended = f"http{e.code}"
    except Exception as e:
        log(f"сбой стрима: {e}; пробую достать итог партии из API")
    finally:
        engine.close()

    # этикет: поздравление победителю в чат партии (эндпоинт работает и после завершения)
    res_now = board.result(claim_draw=True)
    i_lost = (res_now == "1-0" and me_color == chess.BLACK) or \
             (res_now == "0-1" and me_color == chess.WHITE)
    msg = "gg wp, well played!" if i_lost else "gg, good game!"
    try:
        api("POST", f"/api/bot/game/{game_id}/chat", {"room": "player", "text": msg})
    except Exception:
        pass

    pgn = fetch_pgn(game_id)
    if pgn:
        GAMES_DIR.mkdir(exist_ok=True)
        (GAMES_DIR / f"{game_id}.pgn").write_text(pgn)

    # вердикт
    result = ended or board.result(claim_draw=True)
    outcome = None
    if pgn:
        for ln in pgn.splitlines():
            if ln.startswith("[Result"):
                outcome = ln.split('"')[1]
    summary = {
        "game_id": game_id,
        "url": f"https://lichess.org/{game_id}",
        "white": white_name, "black": black_name,
        "me": BOT_NAME, "my_color": "white" if me_color == chess.WHITE else "black",
        "opponent_rating": opp_rating,
        "status": ended, "result": outcome or result,
        "my_moves": len(my_sans),
        "eval_curve": my_evals,
        "pgn_saved": bool(pgn),
        "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    GAMES_DIR.mkdir(exist_ok=True)
    (GAMES_DIR / f"{game_id}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    log(f"итог: {summary['result']} ({ended}) — отчёт {GAMES_DIR}/{game_id}.json")
    # дашборд обновляем после ЛЮБОЙ партии (демон играл вне daily-скрипта —
    # так страница отстаёт на десятки игр, разм. 26.11). Отдельным процессом,
    # чтобы не блокировать стрим событий.
    try:
        subprocess.Popen(
            [str(HERE / ".venv/bin/python"), str(HERE / "pickle_dashboard.py")],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True)
    except Exception as e:
        log(f"не смог запустить обновление дашборда: {e}")
    return summary


def challenge_and_play(user: str, minutes: int, increment: int, rated: bool) -> dict:
    params = {
        "clock.limit": minutes * 60,
        "clock.increment": increment,
        "color": "random",
        "rated": "true" if rated else "false",
    }
    resp = api_json("POST", f"/api/challenge/{user}", params)
    gid = resp["id"]
    log(f"вызов отправлен: {user} ({minutes}+{increment}), партия {resp.get('url')}")
    return play_game(gid)


def accept_ok(c: dict) -> bool:
    tc = c.get("timeControl", {})
    if tc.get("type") != "clock":
        return False
    est = tc.get("limit", 0) + 40 * tc.get("increment", 0)
    return est >= MIN_EST_SECONDS


def daemon_loop():
    log("дежурю: жду входящие вызовы…")
    while True:
        try:
            resp = api("GET", "/api/stream/event")
            for raw in resp:
                line = raw.decode().strip()
                if not line or line.startswith(":"):
                    continue
                ev = json.loads(line)
                t = ev.get("type")
                if t == "challenge":
                    c = ev["challenge"]
                    opp = c["challenger"]["name"]
                    show = c.get("timeControl", {}).get("show", "?")
                    # если в этот момент идёт дневная партия скриптом — не мешаем
                    busy = (HERE / "state/daily.lock").exists()
                    if busy:
                        log(f"вызов от {opp} ({show}) — я занят дневной партией, пропускаю")
                        continue
                    if accept_ok(c):
                        log(f"принимаю вызов от {opp} ({show})")
                        api_json("POST", f"/api/challenge/{c['id']}/accept")
                        # партия играется по gameId, не по id вызова
                        play_game(c.get("gameId") or c["id"])
                    else:
                        log(f"отклоняю вызов от {opp} ({show}) — слишком быстро")
                        try:
                            api_json("POST", f"/api/challenge/{c['id']}/decline")
                        except Exception:
                            pass
        except Exception as e:
            log(f"стрим событий упал: {e}; рестарт через 15с")
            time.sleep(15)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("challenge")
    c.add_argument("user")
    c.add_argument("--minutes", type=int, default=5)
    c.add_argument("--increment", type=int, default=3)
    c.add_argument("--rated", action="store_true")
    p = sub.add_parser("play")
    p.add_argument("game_id")
    sub.add_parser("daemon")
    args = ap.parse_args()
    if args.cmd == "challenge":
        r = challenge_and_play(args.user, args.minutes, args.increment, args.rated)
    elif args.cmd == "play":
        r = play_game(args.game_id)
    else:
        r = daemon_loop()
    print(json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    main()
