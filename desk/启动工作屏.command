#!/bin/zsh
cd -- "${0:A:h}" || exit 1
if /usr/sbin/lsof -nP -iTCP:18765 -sTCP:LISTEN -t 2>/dev/null | /usr/bin/grep -q .; then
  echo '端口 18765 已在使用。工作屏已在线时无需重复启动。'
  exit 0
fi
exec /usr/local/bin/python3 -B run.py --wifi
