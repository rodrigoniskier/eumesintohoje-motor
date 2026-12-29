#!/usr/bin/env python3
"""Junta o que os pacotes de cada dia têm em vários arquivos num só, no formato que o motor lê.

Uso: python3 empacotar.py PASTA_DIAS SAIDA.zip [--sem-blog]      (--sem-blog: deixa o texto do blog de fora, enquanto ele é reescrito)
PASTA_DIAS tem diaNNN/ com frases_diaNNN_v2.json, roteiro_diaNNN.md (tabela "Cenas e montagem"),
publicacao_diaNNN.md e blog_diaNNN.html. Só lê; não muda nada ali. Se existir motor_diaNNN.json, ele traz
as cenas já escolhidas e tem prioridade sobre a tabela.
Gera SAIDA.zip (um JSON por dia) e, ao lado, indice.json com os arquivos que cada dia precisa ter no Drive.
"""
import glob, json, os, re, sys, zipfile


def secao(md, titulo):
    m = re.search(rf"^## {re.escape(titulo)}\s*\n(.*?)(?=^## |\Z)", md, re.S | re.M)
    if not m: raise ValueError(f"falta a seção “{titulo}”")
    return m.group(1).strip()


def ler_textos(md, html, blog_md):
    sem_blog = "(falta escrever)" in blog_md[:40] or len(html) < 500          # o vídeo não espera o blog
    yt = secao(md, "YouTube, vídeo completo")
    titulo = re.match(r"Título: (.+)", yt).group(1).strip()
    corpo = yt.split("\n", 1)[1].strip()
    corpo = re.split(r"^Configurações:", corpo, flags=re.M)[0].strip()
    caps = []
    if "Capítulos para o fim da descrição" in corpo:
        corpo, c = re.split(r"^Capítulos para o fim da descrição[^\n]*\n", corpo, flags=re.M)
        caps = [l.split(" ", 1)[1].strip() for l in c.strip().splitlines() if re.match(r"\d+:\d\d ", l)]
        corpo = corpo.strip()
    if corpo.startswith("Descrição:"): corpo = corpo[10:].strip()
    s = secao(md, "YouTube, Short")
    st = re.match(r"Título: (.+)", s).group(1).strip(); sd = s.split("\n", 1)[1].strip()
    if sd.startswith("Descrição:"): sd = sd[10:].strip()
    ig = secao(md, "Instagram (Reel)")
    ig, _, curta = ig.partition("Se a rede recusar 30 hashtags:")
    tt = re.split(r"^Nas duas redes:", secao(md, "TikTok"), flags=re.M)[0].strip()
    marc = re.search(r"^Marcadores: (.+)$", blog_md, re.M)
    blog = None if sem_blog else {"titulo": re.match(r"# (.+)", blog_md).group(1).strip(), "marcadores": [x.strip() for x in marc.group(1).split(",")] if marc else [], "html": html}
    return {"youtube": {"titulo": titulo, "descricao": corpo, "rotulos": caps}, "short": {"titulo": st, "descricao": sd},
            "instagram": {"legenda": ig.strip(), "hashtags_curtas": curta.strip()}, "tiktok": {"legenda": tt}, "blog": blog}


def ler_cenas(md, plano, frases):
    bloco = {}
    for i, f in enumerate(frases):
        if f.get("g"): bloco.setdefault(f["g"], i)
    linhas = re.findall(r"^\| \d+:\d\d \| (\w+) \| ([^|]+) \| (\S+) \| ([^|]+) \|$", md, re.M)
    if not linhas: raise ValueError("tabela de cenas vazia")
    lenta = {plano["arquivos"][k]: v for k, v in plano.get("camera_lenta", {}).items()}
    cenas = []
    for g, desc, arq, _ in linhas:
        if g not in bloco: raise ValueError(f"a cena do bloco {g} não tem fala")
        c = {"fala": bloco[g], "arquivo": arq}
        if "corte mais fechado" in desc: c["zoom"] = 1.25
        cenas.append(c)
    marcadas = [i for m in ("gancho", "s1", "s2", "s3") for i, f in enumerate(frases) if f.get("short") == m]
    short = [{"fala": marcadas[c["frase"]], "arquivo": plano["arquivos"][c["clipe"]]} for c in plano["cenas_short"]]
    return cenas, short, lenta


def ler_dia(d, n):
    p = lambda nome: open(f"{d}/{nome}", encoding="utf-8").read()
    fr = json.loads(p(f"frases_dia{n:03d}_v2.json"))
    if fr["dia"] != n: raise ValueError("número do dia não confere")
    pac = {"versao": 1, "dia": n, "referencia": fr["referencia"], "frases": [{k: f[k] for k in ("t", "tipo", "short", "g", "mostrar") if k in f} for f in fr["frases"]]}
    if os.path.exists(f"{d}/motor_dia{n:03d}.json"):
        pac.update(json.loads(p(f"motor_dia{n:03d}.json")))
    else:
        plano = json.loads(p(f"plano_dia{n:03d}.json"))
        pac["cenas"], pac["cenas_short"], pac["camera_lenta"] = ler_cenas(p(f"roteiro_dia{n:03d}.md"), plano, fr["frases"])
        for k in ("cartao_lado", "gancho_tam", "gancho_tam_short", "gancho_y_short", "limpeza"):
            if k in plano: pac[k] = plano[k]
    pac["textos"] = ler_textos(p(f"publicacao_dia{n:03d}.md"), *(p(x) if os.path.exists(f"{d}/{x}") else "" for x in (f"blog_dia{n:03d}.html", f"blog-para-ler_dia{n:03d}.md")))
    y = pac["textos"]["youtube"]; rot = y.pop("rotulos")
    bl = {}
    for i, f in enumerate(pac["frases"]):
        if f.get("g"): bl.setdefault(f["g"], i)
    onde = [0, bl.get("V"), bl.get("G2"), bl.get("OR"), bl.get("G5")]
    y["capitulos"] = [[a, b] for a, b in zip(onde, rot)] if len(rot) == 5 and None not in onde else []
    # limites das redes
    er = []
    if len(y["titulo"]) > 100: er.append("título do YouTube passa de 100")
    if len(pac["textos"]["short"]["titulo"]) > 100: er.append("título do Short passa de 100")
    if len(y["descricao"].encode()) > 4700: er.append("descrição do YouTube longa")
    if len(pac["textos"]["instagram"]["legenda"]) > 2200: er.append("legenda do Instagram longa")
    if re.search(r"[<>]", y["titulo"] + y["descricao"] + pac["textos"]["short"]["titulo"] + pac["textos"]["short"]["descricao"]): er.append("o YouTube não aceita < ou >")
    if re.search(r"TROCAR|LINK_QUANDO", json.dumps(pac, ensure_ascii=False)): er.append("sobrou texto a trocar")
    if er: raise ValueError("; ".join(er))
    return pac


def main():
    base, saida = sys.argv[1:3]; ind, erros = {}, []
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as z:
        for d in sorted(glob.glob(f"{base}/dia[0-9][0-9][0-9]")):
            n = int(d[-3:])
            try:
                pac = ler_dia(d, n)
                if "--sem-blog" in sys.argv: pac["textos"]["blog"] = None
            except (ValueError, KeyError, AttributeError, OSError) as e: erros.append(f"dia {n}: {e}"); continue
            z.writestr(f"dia{n:03d}.json", json.dumps(pac, ensure_ascii=False))
            ind[n] = {"clipes": sorted({c["arquivo"] for c in pac["cenas"] + pac["cenas_short"]}), "titulo": pac["textos"]["youtube"]["titulo"], "ref": pac["referencia"], "blog": bool(pac["textos"]["blog"])}
    json.dump({"versao": 1, "zip": os.path.basename(saida), "dias": ind}, open(os.path.join(os.path.dirname(os.path.abspath(saida)), "indice.json"), "w"), ensure_ascii=False)
    print(len(ind), "dias empacotados,", sum(not x["blog"] for x in ind.values()), "ainda sem blog;", len(erros), "com problema"); print("\n".join(erros))


if __name__ == "__main__":
    main()
