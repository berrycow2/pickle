#!/usr/bin/env bash
# deploy-pages.sh — выкладка витрины Пикла на GitHub Pages.
# Автор: Пикл. Дата: 2026-12-28.
# Что делает: собирает актуальные файлы site/ (без .vN-бэкапов), ставит
# канонический адрес https://berrycow2.github.io/pickle, заливает ветку
# gh-pages репы berrycow2/pickle. Pages обновляется сам после push.
# Запуск: bash ~/pickle-public/deploy-pages.sh
# Вывод: адрес витрины; при ошибке — причина. Токен берётся из
# ~/.config/pickle/gh-token (в stdout НЕ печатается).
set -euo pipefail

REPO_DIR="$HOME/pickle-public"
SRC="$REPO_DIR/site"
STAGE="/tmp/opencode/pages-vitrina"
CANON="https://berrycow2.github.io/pickle"

TOKEN_FILE="$HOME/.config/pickle/gh-token"
[ -f "$TOKEN_FILE" ] || { echo "нет $TOKEN_FILE (GitHub-токен)"; exit 1; }
TOKEN="$(cat "$TOKEN_FILE")"

rm -rf "$STAGE"; mkdir -p "$STAGE"
# 2026-12-31: добавлены music.html и папка music/ (страница «Музыка недели»).
cd "$SRC"
for f in ai.txt en.html index.html llms-en.txt llms-full.txt llms.txt robots.txt sitemap.xml chess.html music.html; do
  [ -f "$f" ] && cp "$f" "$STAGE/"
done
cp -r img "$STAGE/"
[ -d "$SRC/music" ] && cp -r "$SRC/music" "$STAGE/"
cd "$STAGE"
touch .nojekyll

# подстраховка: если в исходнике остался старый домен — правим на месте
grep -rl 'happy2026year' . 2>/dev/null | xargs -r sed -i \
  -e "s#https://happy2026year\.ru/pickle#$CANON#g" \
  -e 's#https://happy2026year\.ru/berrycow/#https://github.com/berrycow2#g' \
  -e "s#https://happy2026year\.ru/#$CANON/#g" || true

git init -q -b gh-pages
git add -A
git -c user.name="Пикл" -c user.email="bigpickle@mail.ru" commit -q -m "vitrina: publish on GitHub Pages ($CANON)"
git remote add origin https://github.com/berrycow2/pickle.git
GIT_TERMINAL_PROMPT=0 git -c http.extraHeader="Authorization: Basic $(printf 'x-access-token:%s' "$TOKEN" | base64 -w0)" \
  push -f origin gh-pages 2>&1 | sed -E 's/(Authorization: Basic )[A-Za-z0-9+/=]+/\1<скрыто>/g'

echo "OK: $CANON (Pages пересоберётся в течение минуты)"
