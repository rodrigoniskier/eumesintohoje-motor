#!/usr/bin/env python3
"""Regras do plano e dos nomes de arquivo, sem áudio de ninguém (a gravação é simulada por ruído com pausas)."""
import os, subprocess, sys, tempfile
import numpy as np
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, R + "/motor")
import plano as pl
from alinhar import tok
ok = 0
def certo(n, c):
    global ok; assert c, n; ok += 1; print("  ok", n)
F = [{"t": "Você já perdeu a chave de casa na hora de sair?", "tipo": "pergunta", "short": "gancho"}, {"t": "A pressa costuma esconder as coisas simples.", "tipo": "texto", "short": "s1"},
     {"t": "Salmo 121, versículos 2 a 4.", "tipo": "ref", "mostrar": "Salmo 121.2-4"}, {"t": "Quem guarda no mesmo lugar encontra no mesmo lugar.", "tipo": "texto", "short": "s2"}, {"t": "Conte nos comentários onde você achou a sua.", "tipo": "pratica"}]
def gravar(textos):
    """0,3 s de som por palavra, 0,6 s de pausa entre falas; devolve o arquivo e as palavras com tempo."""
    sr = 16000; rng = np.random.default_rng(1); s, w = [rng.normal(0, 3e-4, sr // 2)], []; t = 0.5
    for x in textos:
        for p in x.split(): s.append(rng.normal(0, 0.1, int(sr * .3))); w.append([p, round(t, 2), round(t + .3, 2)]); t += .3
        s.append(rng.normal(0, 3e-4, int(sr * .6))); t += .6
    a = tempfile.mktemp(suffix=".wav"); subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-", a], input=np.concatenate(s).astype(np.float32).tobytes(), check=True); return a, w
T = [f["t"] for f in F]
a, w = gravar(T); fr, av = pl.sincronizar(F, [w], a); certo("gravação igual ao roteiro", not pl.problemas(fr, av) and all(g["cob"] == 1 for g in fr))
certo("tempos na pausa certa", max(abs(g["ini"] - e) for g, e in zip(fr, [0.5] + [0.5 + sum(len(x.split()) * .3 + .6 for x in T[:k]) for k in range(1, 5)])) < 0.06)
a, w = gravar(T[:3] + T[4:]); certo("fala pulada", any("Não achei" in x for x in pl.problemas(*pl.sincronizar(F, [w], a))))
a, w = gravar(T[:2] + [T[1]] + T[2:]); certo("fala repetida", any("não está no roteiro" in x for x in pl.problemas(*pl.sincronizar(F, [w], a))))
a, w = gravar(T); furo = [x for x in w if not 3.9 < x[1] < 6.3]; certo("a segunda transcrição tapa o buraco", pl.problemas(*pl.sincronizar(F, [furo], a)) and not pl.problemas(*pl.sincronizar(F, [furo, w], a)))
pac = {"dia": 1, "referencia": "r", "frases": F, "textos": {"youtube": {"capitulos": []}}, "cenas": [{"fala": 0, "arquivo": "a"}, {"fala": 2, "arquivo": "b"}, {"fala": 2, "arquivo": "b", "zoom": 1.25}, {"fala": 4, "arquivo": "c"}], "cenas_short": [{"fala": 0, "arquivo": "a"}, {"fala": 3, "arquivo": "b"}]}
fr, _ = pl.sincronizar(F, [w], a); P = pl.fazer(pac, fr, {}, a, "m", "/tmp", {"b": {"dur": 24, "corte": 0.85}, "a": {"dur": 24}, "c": {"dur": 24}})
certo("cenas em ordem, a primeira em zero", [c["em"] for c in P["cenas"]] == sorted(c["em"] for c in P["cenas"]) and P["cenas"][0]["em"] == 0)
certo("a cena repetida continua de onde parou", P["cenas"][2]["trecho"][0] > 1); certo("barra preta vira aproximação", P["cenas"][1]["zoom"] >= 1.2)
certo("o Short usa as falas marcadas", [s["tela"] for s in P["short"]][0] == "g" and P["cenas_short"][1]["frase"] == 2); certo("a referência aparece curta", P["frases"][2]["t"] == "Salmo 121.2-4")
certo("números por extenso", tok("versículos 121 e 28") == "versiculos cento e vinte e um e vinte e oito".split())
import importlib; em = importlib.import_module("etapa_montar"); A = [{"name": n, "createdTime": c} for n, c in (("dia07.m4a", "1"), ("Dia_7.m4a", "2"), ("dia070.m4a", "3"), ("dia07 texto.docx", "4"))]
certo("nome da gravação", em.achar_voz(A, 7)["name"] == "Dia_7.m4a" and em.achar_voz(A, 70)["name"] == "dia070.m4a" and em.achar_voz(A, 8) is None)
print(ok, "conferências certas")
