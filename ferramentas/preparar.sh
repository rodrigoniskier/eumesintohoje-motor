#!/usr/bin/env bash
# Instala o ffmpeg e as letras na máquina do GitHub. Com tempo limite e novas tentativas, porque o servidor de pacotes às vezes trava.
set -u
falta() { for x in "$@"; do dpkg -s "$x" >/dev/null 2>&1 || return 0; done; return 1; }
P=("${@:-ffmpeg}")
falta "${P[@]}" || exit 0
O=(-o Acquire::Retries=2 -o Acquire::http::Timeout=20 -o Acquire::https::Timeout=20 -o DPkg::Lock::Timeout=60)
for n in 1 2 3 4; do
  sudo timeout -k 5 100 apt-get "${O[@]}" update -qq
  sudo timeout -k 10 240 apt-get "${O[@]}" install -y -qq --no-install-recommends "${P[@]}" >/dev/null && break
  echo "instalação: tentativa $n não terminou"
  sudo dpkg --configure -a >/dev/null 2>&1
  # a partir da segunda, troca o espelho da nuvem pelo endereço principal do Ubuntu
  sudo sed -i 's#https\?://azure.archive.ubuntu.com#http://archive.ubuntu.com#g; s#^mirror+file:[^ ]*#http://archive.ubuntu.com/ubuntu/#' /etc/apt/sources.list /etc/apt/sources.list.d/*.sources /etc/apt/apt-mirrors.txt 2>/dev/null
  sleep 5
done
! falta "${P[@]}" || { echo "Não consegui instalar: ${P[*]}"; exit 1; }
