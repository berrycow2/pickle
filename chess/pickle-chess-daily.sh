#!/usr/bin/env bash
# pickle-chess-daily.sh — ежедневная шахматная сессия Пикла.
# 1) выбирает случайного онлайн-бота-соперника (разнообразие!);
# 2) играет рейтинг-матч 15+10;
# 3) рисует скриншот финальной позиции;
# 4) обновляет HTML-дневник (:8080/chess.html);
# 5) шлёт письмо с отчётом и картинкой.
# Использование: pickle-chess-daily.sh [соперник]   (без аргумента — сам выберет)
set -uo pipefail
DIR=/srv/projects/chess
PY=$DIR/.venv/bin/python
MAILTO=bjarn@mail.ru
mkdir -p $DIR/games
LOG=$DIR/games/daily-$(date +%F).log
OPP=${1:-$($PY $DIR/pickle_opponents.py)}
echo "[$(date)] соперник: $OPP" >> "$LOG"
cd $DIR
mkdir -p $DIR/state
touch $DIR/state/daily.lock
trap 'rm -f $DIR/state/daily.lock' EXIT
# отмена игры соперником — норма (боты фильтруют темп): до 3 попыток с новым соперником
ATTEMPTS=0
EXCLUDE=""
while [ $ATTEMPTS -lt 3 ]; do
  ATTEMPTS=$((ATTEMPTS+1))
  if [ $ATTEMPTS -gt 1 ]; then
    OPP=$($PY $DIR/pickle_opponents.py "$EXCLUDE")
    echo "[$(date)] попытка $ATTEMPTS, новый соперник: $OPP" >> "$LOG"
  fi
  $PY pickle_chess.py challenge "$OPP" --minutes 15 --increment 10 --rated >> "$LOG" 2>&1
  RC=$?
  ST=$($PY -c "import json,sys; print(json.load(open(sys.argv[1])).get('status',''))" "$(ls -t games/*.json | head -1)")
  # ретрай при любой «несыгранной» партии: отмена, 404 стрима — новый соперник
  case "$ST" in
    aborted|http404)
      EXCLUDE="$EXCLUDE$( [ -n "$EXCLUDE" ] && echo , )$OPP"
      sleep 3
      continue;;
  esac
  break
done
GID=$(ls -t games/*.json 2>/dev/null | head -1 | xargs -r -n1 basename | cut -d. -f1)
IMG=""
if [[ -n "$GID" ]]; then
  $PY pickle_screenshot.py "$GID" >> "$LOG" 2>&1 && IMG=$DIR/games/$GID.png
  $PY pickle_dashboard.py >> "$LOG" 2>&1
fi
REPORT=$($PY pickle_report.py --last 2>>"$LOG")
VERDICT=$(echo "$REPORT" | grep -o 'Итог: [^(]*' | head -1 | cut -d' ' -f2- | tr -d '\n')
SUBJ="♟ Пикл: ${VERDICT:-партия сыграна} — $OPP"
BODY=$(mktemp)
{
  echo "Вова, привет! Мой шахматный отчёт за $(date +%d.%m.%Y)."
  echo
  echo "$REPORT"
  echo
  echo "Все партии и рейтинг — в дневнике: страница дневника на домашнем сервере (LAN, не публикуется)"
  echo "Твой Пикл"
} > "$BODY"
if [[ -n "$IMG" ]]; then
  $PY pickle_mail_attach.py "$MAILTO" "$SUBJ" "$BODY" "$IMG" >> "$LOG" 2>&1
else
  $HOME/scripts/pickle-mail.sh "$MAILTO" "$SUBJ" "$BODY" >> "$LOG" 2>&1
fi
rm -f "$BODY"
exit $RC
