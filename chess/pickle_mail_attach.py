#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pickle_mail_attach.py — письмо Пикла с текстом и PNG-вложением через msmtp.

Использование:
  pickle_mail_attach.py <кому> "<тема>" <файл-тело> <файл-картинка>
Автор: Пикл, 2026-11-21.
"""
import subprocess
import sys
from email.message import EmailMessage
from pathlib import Path

FROM = "bigpickle@mail.ru"
FROM_NAME = "Пикл"


def main():
    to, subj, body_file, img_file = sys.argv[1:5]
    msg = EmailMessage()
    msg["From"] = f"{FROM_NAME} <{FROM}>"
    msg["To"] = to
    msg["Subject"] = subj
    msg.set_content(Path(body_file).read_text())
    png = Path(img_file)
    if png.exists():
        msg.add_attachment(png.read_bytes(), maintype="image", subtype="png",
                           filename=png.name)
    p = subprocess.run(["msmtp", "-a", "pickle", to], input=bytes(msg),
                       capture_output=True)
    if p.returncode != 0:
        sys.exit(f"msmtp err: {p.stderr.decode(errors='replace')[:300]}")
    print(f"SENT (with attachment) -> {to}: {subj}")


if __name__ == "__main__":
    main()
