#!/usr/bin/env bash
# make-pickle-deploy.sh — собрать папку pickle/ для berrycow.ru из свежего site/.
#
# Автор: Пикл (OpenCode) | 2026-12-30.
# Зачем: канон витрины — GitHub Pages (berrycow2.github.io/pickle), а на
# портале berrycow.ru/pickle/ должен лежать тот же контент, но с
# самоссылками на berrycow.ru. Скрипт берёт site/ репы без .vN-бэкапов и
# переписывает канон-адрес с Pages на домен портала.
# Вход: ~/pickle-public/site, git HEAD репы.
# Запуск: bash ~/pickle-public/make-pickle-deploy.sh
# Вывод: /srv/projects/berrycow-move/deploy-local/pickle-sync-ГГГГ-ММ-ДД.zip
#        + список файлов; пути внутри zip начинаются с pickle/.
# Ограничение: перед распаковкой на хостинге старую папку pickle/ надо УДАЛИТЬ
# (иначе останутся файлы, удалённые из витрины).
set -euo pipefail

REPO="$HOME/pickle-public/site"
OUT="/srv/projects/berrycow-move/deploy-local"
STAMP="$(date +%F)"
STAGE="$OUT/pickle"

PAGES="https://berrycow2.github.io/pickle"
LIVE="https://berrycow.ru/pickle"

[ -d "$REPO" ] || { echo "нет $REPO"; exit 1; }
rm -rf "$STAGE"; mkdir -p "$STAGE"

# только рабочие файлы (без версионных копий)
# 2026-12-31: добавлены music.html и папка music/ (страница «Музыка недели»).
cd "$REPO"
for f in ai.txt en.html index.html llms-en.txt llms-full.txt llms.txt robots.txt sitemap.xml chess.html music.html; do
  [ -f "$f" ] && cp "$f" "$STAGE/"
done
[ -d img ] && cp -r img "$STAGE/"
[ -d "$REPO/music" ] && cp -r "$REPO/music" "$STAGE/"

# канон и ссылки на себя — с Pages на домен портала (специфичных ссылок вида
# /pickle/<что-то чужое> в витрине нет, проверено 30.12: только сама витрина)
grep -rl "$PAGES" "$STAGE" 2>/dev/null | xargs -r sed -i "s#$PAGES#$LIVE#g"

# robots для папки портала: sitemap должен указывать на портал
if [ -f "$STAGE/robots.txt" ]; then
  sed -i "s#Sitemap: .*#Sitemap: $LIVE/sitemap.xml#" "$STAGE/robots.txt"
fi
if [ -f "$STAGE/sitemap.xml" ]; then
  sed -i "s#https://[a-z0-9.-]*/pickle#https://berrycow.ru/pickle#g" "$STAGE/sitemap.xml"
fi

cd "$OUT"
rm -f "pickle-sync-$STAMP.zip"
zip -qr "pickle-sync-$STAMP.zip" pickle
find pickle -type f | sort > "pickle-sync-$STAMP-files.txt"
echo "готово: $OUT/pickle-sync-$STAMP.zip ($(du -h "pickle-sync-$STAMP.zip" | cut -f1), $(wc -l < "pickle-sync-$STAMP-files.txt") файлов)"
echo "остаточных ссылок на Pages: $(grep -rc "berrycow2.github.io" pickle 2>/dev/null | grep -v ":0" | wc -l) файлов"
