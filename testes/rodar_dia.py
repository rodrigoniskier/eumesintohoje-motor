#!/usr/bin/env python3
"""Roda a etapa 1 inteira num Drive simulado, com arquivos desta máquina. Uso: rodar_dia.py DIA pacotes.zip voz musica pasta_clipes saida [transcricoes.json ...]"""
import json, os, shutil, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [R + "/motor", R + "/testes"]
import etapa_montar as em, lenta
from drive import Drive
from servidor_falso import Mundo, servidor
dia, zp, voz, mus, clipes, saida, *tr = sys.argv[1:]
m = Mundo(); s, base = servidor(m); raiz = m.pasta(None, "raiz"); P = {"raiz": raiz, **{k: m.pasta(raiz, k) for k in ("banco", "pacotes", "lentos", "dias")}}; g = m.pasta(P["banco"], "1-gancho")
ler = lambda c: open(c, "rb").read()
m.por(P["pacotes"], "pacotes.zip", ler(zp)); m.por(raiz, f"dia{int(dia):02d}" + os.path.splitext(voz)[1], ler(voz)); m.por(raiz, "TRILHA_SUAVE_01.mp3", ler(mus))
for f in os.listdir(clipes):
    if f.endswith(".mp4"): m.por(g, f, ler(f"{clipes}/{f}"))
if os.path.isdir(clipes + "/lentos"):
    for f in os.listdir(clipes + "/lentos"): m.por(P["lentos"], f, ler(f"{clipes}/lentos/{f}"))
fila = [json.load(open(t)) for t in tr]
r = em.fazer({"dia": dia, "id": "teste", "pastas": P}, Drive("x", base), (lambda a, mod: fila.pop(0)) if tr else None)
os.makedirs(saida, exist_ok=True); json.dump(r, open(f"{saida}/resultado.json", "w"), ensure_ascii=False, indent=1)
for k in ("completo", "short"):
    if "arquivos" in r: shutil.copy(f"{em.W}/{k}.mp4", f"{saida}/dia{int(dia):03d}_{k}.mp4")
os.makedirs(saida + "/lentos", exist_ok=True)
for a in m.filhos(P["lentos"]): open(f"{saida}/lentos/{a['name']}", "wb").write(m.arq[a["id"]]["dados"])
print({k: v for k, v in r.items() if k not in ("textos", "origem", "plano_cenas")})
