#!/usr/bin/env python3
"""Alinha a gravação ao roteiro sem tempo dado à mão.

1. recebe as palavras com tempo (faster-whisper, no GitHub, sem API paga);
2. casa palavra a palavra com o roteiro (alinhamento global que tolera erro de reconhecimento);
3. ajusta começo e fim de cada frase ao silêncio medido no próprio áudio;
4. diz o que não bate: frase não encontrada, palavra trocada, fala repetida ou fora do roteiro.
"""
import difflib, re, subprocess, unicodedata
import numpy as np
Q = 0.01
U = "zero um dois tres quatro cinco seis sete oito nove dez onze doze treze quatorze quinze dezesseis dezessete dezoito dezenove".split()
D = "_ _ vinte trinta quarenta cinquenta sessenta setenta oitenta noventa".split()
C = "_ cento duzentos trezentos quatrocentos quinhentos seiscentos setecentos oitocentos novecentos".split()


def extenso(n):
    if n == 100: return ["cem"]
    r = []
    if n >= 100: r.append(C[n // 100]); n %= 100; r += ["e"] if n else []
    if n >= 20: r.append(D[n // 10]); n %= 10; r += ["e"] if n else []
    if n or not r: r.append(U[n])
    return r


def tok(s):
    s = "".join(c for c in unicodedata.normalize("NFKD", s.lower().replace("@eumesintohoje", "arroba eu me sinto hoje")) if not unicodedata.combining(c))
    out = []
    for w in re.findall(r"[a-z]+|\d+", s):
        out += extenso(int(w)) if w.isdigit() and int(w) < 1000 else [w]
    return out


def audio(p):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-ac", "1", "-ar", "16000", "-af", "highpass=f=90", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32); n = int(16000 * Q); k = len(x) // n
    db = 20 * np.log10(np.sqrt((x[:k * n].reshape(k, n) ** 2).mean(1)) + 1e-7)
    db = np.convolve(db, np.ones(3) / 3, "same")
    # limiar que acompanha o ruído de fundo: há trechos da gravação com ventilador ou rua
    J = 400; v = np.lib.stride_tricks.sliding_window_view(np.pad(db, J, mode="reflect"), 2 * J + 1)[::20]
    piso = np.repeat(np.percentile(v, 8, axis=1), 20)[:len(db)]; pico = np.repeat(np.percentile(v, 95, axis=1), 20)[:len(db)]
    piso = np.maximum(piso, np.percentile(db, 3))
    return db, piso + 0.32 * (pico - piso)


def silencios(db, lim, minimo=0.10):
    q = db < lim; r = []; i = 0
    while i < len(q):
        if q[i]:
            j = i
            while j < len(q) and q[j]: j += 1
            if (j - i) * Q >= minimo: r.append((i * Q, j * Q))
            i = j
        else: i += 1
    return r


def unir(sil, db, lim):
    """Respiração e estalo no meio da pausa não separam a pausa em duas: som curto e fraco entre dois silêncios vira silêncio."""
    J = 400; r = []
    for a, b in sil:
        if r:
            i, j = int(round(r[-1][1] / Q)), int(round(a / Q)); som = db[i:j]
            fala = np.percentile(db[max(0, i - J):j + J], 90)
            if (j - i) * Q < 0.12 or ((j - i) * Q < 0.55 and som.max() < lim[i] + 0.42 * (fala - lim[i])):
                r[-1] = (r[-1][0], b); continue
        r.append((a, b))
    return r


def casar(ref, hip):
    """Needleman-Wunsch; devolve lista de (i ou None, j ou None, semelhança)."""
    sim = {}
    def s(a, b):
        if a == b: return 1.0
        k = (a, b)
        if k not in sim: sim[k] = difflib.SequenceMatcher(None, a, b).ratio()
        return sim[k]
    n, m = len(ref), len(hip); G = -0.6
    S = np.zeros((n + 1, m + 1)); S[:, 0] = np.arange(n + 1) * G; S[0] = np.arange(m + 1) * G
    T = np.zeros((n + 1, m + 1), np.int8)
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            v = s(ref[i - 1], hip[j - 1])
            o = (S[i - 1, j - 1] + (2 * v - 0.9), S[i - 1, j] + G, S[i, j - 1] + G)
            T[i, j] = k = int(np.argmax(o)); S[i, j] = o[k]
    i, j, r = n, m, []
    while i or j:
        k = T[i, j] if i and j else (1 if i else 2)
        if k == 0: r.append((i - 1, j - 1, s(ref[i - 1], hip[j - 1]))); i -= 1; j -= 1
        elif k == 1: r.append((i - 1, None, 0)); i -= 1
        else: r.append((None, j - 1, 0)); j -= 1
    return r[::-1]


def alinhar(frases, palavras, arq):
    """frases: textos falados. Devolve [{ini, fim, cob}], avisos."""
    db, lim = audio(arq); sil = unir(silencios(db, lim, 0.06), db, lim); sil = [x for x in sil if x[1] - x[0] >= 0.10]; dur = len(db) * Q
    ref, dono = [], []
    for k, f in enumerate(frases):
        t = tok(f); ref += t; dono += [k] * len(t)
    hip, hw = [], []
    for j, w in enumerate(palavras):
        for t in tok(w[0]): hip.append(t); hw.append(j)
    par = casar(ref, hip); n = len(frases)
    ok, tot, pri, ult = [0] * n, [0] * n, [None] * n, [None] * n
    avisos, extra = [], []
    def fecha():
        # fala de 4 palavras ou mais que não está no roteiro: repetição ou comentário
        if len(extra) >= 4: avisos.append(("fala fora do roteiro", round(palavras[hw[extra[0]]][1], 1), " ".join(hip[e] for e in extra)))
        extra.clear()
    for i, j, s in par:
        if i is None: extra.append(j); continue
        fecha(); k = dono[i]; tot[k] += 1
        if j is not None and s >= 0.6:
            ok[k] += 1
        if j is not None and s >= 0.45:
            pri[k] = hw[j] if pri[k] is None else pri[k]; ult[k] = hw[j]
    fecha()
    r = []
    for k in range(n):
        cob = ok[k] / max(1, tot[k])
        if pri[k] is None:
            avisos.append(("frase não encontrada", None, frases[k])); r.append(None); continue
        r.append([palavras[pri[k]][1], palavras[ult[k]][2], cob])
        if cob < 0.75: avisos.append(("frase com muita diferença", round(palavras[pri[k]][1], 1), f"{cob:.0%}: {frases[k]}"))
    # fronteira entre duas frases = o maior silêncio perto da troca de palavras
    lim_ = [None] * (n + 1)
    for k in range(n - 1):
        if r[k] is None or r[k + 1] is None: continue
        a, b = r[k][1], r[k + 1][0]
        pa, pb = palavras[ult[k]], palavras[pri[k + 1]]
        c = [(x, y) for x, y in sil if y > min(a, b) - 0.45 and x < max(a, b) + 0.45 and (x + y) / 2 > pa[1] and (x + y) / 2 < pb[2]]
        if c:
            lim_[k + 1] = max(c, key=lambda s: min(s[1] - s[0], 1.2) - 0.8 * abs((s[0] + s[1]) / 2 - (a + b) / 2) / max(1, b - a))
        else:
            avisos.append(("sem pausa entre as frases", round(a, 1), frases[k][-40:] + " | " + frases[k + 1][:40]))
    for k in range(n):
        if r[k] is None: continue
        if k and lim_[k]: r[k][0] = lim_[k][1]
        elif not k:
            antes = [y for x, y in sil if x <= r[k][0] + 0.3 and y < palavras[pri[k]][2]]; r[k][0] = max(antes) if antes else r[k][0]
        if k < n - 1 and lim_[k + 1]: r[k][1] = lim_[k + 1][0]
        elif k == n - 1:
            dep = [x for x, y in sil if x >= r[k][1] - 0.5]; r[k][1] = min(dep) if dep else min(dur, r[k][1])
    return [None if x is None else {"ini": round(x[0], 2), "fim": round(x[1], 2), "cob": round(x[2], 2)} for x in r], avisos
