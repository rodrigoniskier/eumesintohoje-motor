"""Do pacote do dia (roteiro, cenas e textos) + palavras com tempo = plano pronto para montar, sem tempo dado à mão."""
import re
from alinhar import alinhar

MARCAS = ("gancho", "s1", "s2", "s3")


def partir(t, maxc=92):
    """Quebra a fala em telas curtas: por frase e, se ainda for longa, em ';', ':' ou ','."""
    out = []
    for x in (x.strip() for x in re.split(r"(?<=[.?!])(?=\s+[“A-ZÀ-Ú])|(?<=[.?!]”)\s+", t) if x.strip()):
        while len(x) > maxc:
            c = [m.end() for m in re.finditer(r"[;:,]\s", x) if 22 < m.end() < len(x) - 16]
            if not c:
                break
            k = min(c, key=lambda i: abs(i - min(len(x) / 2, maxc)) - (12 if x[i - 2] in ";:" else 0))
            out.append(x[:k].strip()); x = x[k:].strip()
        out.append(x)
    return out


def telas(frases):
    """Falas do roteiro partidas em telas; cada tela lembra de que fala veio."""
    fr = []
    for n, f in enumerate(frases):
        for p in [f["t"]] if f["tipo"] == "ref" else partir(f["t"]):
            fr.append({"t": p, "tipo": {"pratica": "texto", "final": "texto"}.get(f["tipo"], f["tipo"]), "orig": f["tipo"],
                       "fala": n, "short": f.get("short"), "legenda": f["tipo"] in ("pratica", "final")})
    return fr


def sincronizar(frases, transcricoes, voz):
    """transcricoes: uma ou duas listas de palavras. As palavras da segunda entram só no trecho em que a primeira falhou."""
    fr = telas(frases); textos = [g["t"] for g in fr]
    rs = [alinhar(textos, w, voz) for w in transcricoes]
    tempos, avisos = rs[0]; troca = []
    if len(rs) > 1:
        cob = lambda r, k: r[0][k]["cob"] if r[0][k] else 0
        for k in range(len(fr)):
            if cob(rs[0], k) < 0.75 and cob(rs[1], k) > cob(rs[0], k):
                if troca and k == troca[-1][-1] + 1: troca[-1].append(k)
                else: troca.append([k])
        w = list(transcricoes[0])
        for g in troca:
            r1 = rs[1][0]
            a = r1[g[0] - 1]["fim"] if g[0] and r1[g[0] - 1] else 0
            b = r1[g[-1] + 1]["ini"] if g[-1] + 1 < len(fr) and r1[g[-1] + 1] else 1e9
            meio = lambda x: (x[1] + x[2]) / 2
            w = [x for x in w if meio(x) < a] + [x for x in transcricoes[1] if a <= meio(x) < b] + [x for x in w if meio(x) >= b]
        if troca:
            tempos, avisos = alinhar(textos, w, voz)
    for g, t in zip(fr, tempos):
        g.update(t or {"ini": None, "fim": None, "cob": 0})
    return fr, avisos


def problemas(fr, avisos):
    """O que impede a montagem (a tela mostraria uma coisa e a voz diria outra)."""
    ruins = [g for g in fr if g["ini"] is None or g["cob"] < 0.5]
    fora = [a for a in avisos if a[0] == "fala fora do roteiro"]
    ordem = [(a, b) for a, b in zip(fr, fr[1:]) if a["fim"] and b["ini"] and b["ini"] < a["fim"] - 0.05]
    r = [f"Não achei na gravação: “{g['t']}”" for g in ruins]
    r += [f"Perto de {int(t // 60)}:{int(t % 60):02d} há uma fala que não está no roteiro: “{x}”" for _, t, x in fora]
    r += [f"Falas fora de ordem perto de “{b['t'][:60]}”" for _, b in ordem]
    return r


def _tempos_das_cenas(cenas, fr):
    """Começo de cada cena em segundos da gravação: 0,5 s antes da primeira tela da fala. Fala repetida em várias cenas é
    dividida na troca de tela mais próxima da fração pedida."""
    ini = []
    grupos = []
    for c in cenas:
        if grupos and grupos[-1][0]["fala"] == c["fala"]: grupos[-1].append(c)
        else: grupos.append([c])
    for n, g in enumerate(grupos):
        a = next(i for i, x in enumerate(fr) if x["fala"] >= g[0]["fala"])
        b = next((i for i, x in enumerate(fr) if n + 1 < len(grupos) and x["fala"] >= grupos[n + 1][0]["fala"]), len(fr))
        t0, t1 = fr[a]["ini"], fr[b - 1]["fim"]
        for k in range(len(g)):
            if k == 0: ini.append(t0 - 0.5); continue
            alvo = t0 + (t1 - t0) * k / len(g)
            c = [x["ini"] - 0.3 for x in fr[a + 1:b] if x["ini"] - 0.3 > ini[-1] + 3]
            ini.append(min(c, key=lambda t: abs(t - alvo)) if c else alvo)
    return ini


def fazer(pacote, fr, clipes, voz, musica, tmp, clipe_info=None):
    """clipes: {arquivo: caminho do clipe já em câmera lenta}. clipe_info: {arquivo: {"dur", "corte"}} vindo da conferência das cenas."""
    info = clipe_info or {}
    refs = [f.get("mostrar", f["t"]) for f in pacote["frases"]]
    frases = []
    for g in fr:
        f = {"ini": g["ini"], "fim": g["fim"], "t": refs[g["fala"]] if g["orig"] == "ref" else g["t"], "tipo": g["tipo"]}
        if g["legenda"]: f["legenda"] = True
        frases.append(f)
    n0 = sum(1 for g in fr if g["fala"] == 0)          # o gancho aparece inteiro, grande, de uma vez
    # telas de abertura do mesmo bloco G0 seguem no painel
    frases = [dict(frases[0], fim=frases[n0 - 1]["fim"], t=pacote["frases"][0]["t"])] + frases[n0:]

    def cena(c, dur, gasto):
        d = info.get(c["arquivo"], {}).get("dur", 25)
        r = {k: c[k] for k in ("zoom", "foco", "ritmo", "desfoque") if k in c}
        corte = info.get(c["arquivo"], {}).get("corte", 1.0)
        if corte < 0.995:                              # barras pretas do gerador: aproxima até sumirem
            r["zoom"] = max(r.get("zoom", 1.0), round(1.02 / corte, 3)); r["foco"] = c.get("foco", [0.5, 0.5])
        if "trecho" in c: r["trecho"] = c["trecho"]
        else:
            a = gasto.get(c["arquivo"], 0)
            if d - a < 4: a = 0                        # clipe já todo usado: recomeça
            r["trecho"] = [round(a, 2), round(min(d, a + dur + 1), 2)]
        gasto[c["arquivo"]] = r["trecho"][0] + dur
        r["clipe"] = c["arquivo"]
        return r

    ini = _tempos_das_cenas(pacote["cenas"], fr); ini[0] = 0.0
    fim = fr[-1]["fim"] + 10
    gasto = {}
    cs = [dict(cena(c, (ini + [fim])[k + 1] - ini[k], gasto), em=round(ini[k], 2)) for k, c in enumerate(pacote["cenas"])]

    sh, de = [], {}
    for marca in MARCAS:
        g = [x for x in fr if x["short"] == marca]
        if marca == "gancho" and g:
            de.update({x["fala"]: 0 for x in g}); g = [dict(g[0], fim=g[-1]["fim"], tipo="pergunta", tela="g")]
        for k, x in enumerate(g):
            de.setdefault(x["fala"], len(sh))
            sh.append(dict(ini=x["ini"], fim=x["fim"], tela=x.get("tela", x["t"]), tipo=x["tipo"], depois=0.3 if k == len(g) - 1 else 0.15))
    gasto = {}; css = []
    pos = [sum(s["fim"] - s["ini"] + 0.26 + s["depois"] for s in sh[:i]) for i in range(len(sh) + 1)]
    marc = [de[c["fala"]] for c in pacote["cenas_short"]]
    for k, c in enumerate(pacote["cenas_short"]):
        css.append(dict(cena(c, pos[marc[k + 1]] - pos[marc[k]] if k + 1 < len(marc) else pos[-1] - pos[marc[k]] + 4, gasto), frase=marc[k]))

    return dict(dia=pacote["dia"], referencia=pacote["referencia"], gancho=pacote["frases"][0].get("mostrar", pacote["frases"][0]["t"]),
                gancho_tam=pacote.get("gancho_tam", 96), gancho_tam_short=pacote.get("gancho_tam_short", 108), gancho_y_short=pacote.get("gancho_y_short", 0.60),
                cartao_lado=pacote.get("cartao_lado", "direita"), tmp=tmp, clipes=clipes, voz=voz, musica=musica,
                limpeza=pacote.get("limpeza", "highpass=f=75,afftdn=nr=8:nf=-50"),
                cena_final_em=round(ini[-1] + 0.3, 2), frases=frases, cenas=cs, short=sh, cenas_short=css)


def capitulos(pacote, fr, duracao):
    """[(fala, rótulo)] -> linhas de capítulo com o tempo do vídeo montado. Vazio se o YouTube fosse recusar."""
    desl = 0.6 - fr[0]["ini"]
    r = []
    for fala, rot in pacote["textos"]["youtube"].get("capitulos", []):
        t = next(g["ini"] for g in fr if g["fala"] >= fala) + desl - 0.4
        r.append((0 if not r else int(t), rot))
    fins = [t for t, _ in r[1:]] + [duracao]
    if len(r) < 3 or any(b - a < 10 for (a, _), b in zip(r, fins)):
        return ""
    return "\n".join(f"{t // 60}:{t % 60:02d} {x}" for t, x in r)
