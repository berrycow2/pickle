#!/usr/bin/env bash
# html2png.sh — HTML-страница → PNG через headless-браузер. Пикл, 25.12.2026.
# Использование: html2png.sh файл.html выход.png [ширина высота]
# Браузер: chromium (Playwright или системный), иначе firefox (Playwright).
# Шум в stderr firefox («SharedDataMap», «XPIProvider») — безвреден, это его расширения.
set -eu
if [ $# -lt 2 ]; then echo "использование: $0 файл.html выход.png [ширина высота]"; exit 1; fi
HTML=$(realpath "$1"); OUT=$2; W=${3:-1920}; H=${4:-1080}
[ -f "$HTML" ] || { echo "нет файла $HTML"; exit 1; }

CHROME=""
for root in "$HOME/.cache/ms-playwright" /root/.cache/ms-playwright; do
  if [ -d "$root" ]; then
    hit=$(find "$root" -path "*chromium*" \( -name chrome -o -name headless_shell \) -type f 2>/dev/null | sort | tail -1)
    [ -n "$hit" ] && CHROME=$hit && break
  fi
done
[ -z "$CHROME" ] && CHROME=$(command -v chromium chromium-browser google-chrome 2>/dev/null | head -1 || true)

FIREFOX=""
for root in "$HOME/.cache/ms-playwright" /root/.cache/ms-playwright; do
  hit=$(find "$root" -path "*firefox*" -name firefox -type f 2>/dev/null | head -1)
  [ -n "$hit" ] && FIREFOX=$hit && break
done

mkdir -p "$(dirname "$OUT")"
if [ -n "$CHROME" ]; then
  timeout 60 "$CHROME" --headless=new --no-sandbox --disable-gpu --hide-scrollbars \
    --force-color-profile=srgb --window-size="$W,$H" --screenshot="$OUT" "file://$HTML" 2>/dev/null || true
elif [ -n "$FIREFOX" ]; then
  timeout 60 "$FIREFOX" --headless --screenshot="$OUT" --window-size="$W,$H" "file://$HTML" 2>/dev/null || true
else
  echo "нет ни chromium, ни firefox (npx playwright install chromium firefox)"; exit 1
fi

if [ -s "$OUT" ]; then identify "$OUT" 2>/dev/null | cut -d' ' -f1-3 || echo "готово: $OUT"; else echo "рендер не удался"; exit 1; fi
