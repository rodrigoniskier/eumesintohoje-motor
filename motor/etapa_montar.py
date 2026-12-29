#!/usr/bin/env python3
"""Etapa 1: do Drive ao vídeo pronto para aprovar. Não publica nada.

Lê o pedido lacrado do painel, baixa a gravação e as cenas do dia, sincroniza, monta, confere e devolve ao Drive o vídeo completo,
o Short e resultado.json. Se faltar arquivo ou a gravação não bater com o roteiro, não monta: escreve o motivo em resultado.json."""
import hashlib, json, os, re, subprocess, sys, time, traceback, unicodedata, zipfile
from concurrent.futures import ThreadPoolExecutor
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI)
import cofre, conferir, lenta, plano as pl
from drive import Drive

W = os.environ.get("MOTOR_TRABALHO", "/tmp/motor"); N = os.cpu_count() or 2


def norma(s): return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not unicodedata.combining(c))


def achar_voz(arquivos, dia):
    """dia07.m4a, dia7.wav, dia_07.m4a, dia 007.mp3: vale a mais recente."""
    c = [a for a in arquivos if re.fullmatch(rf"dia[ _-]?0*{dia}\.(m4a|mp3|wav|aac|ogg)", norma(a["name"]))]
    return max(c, key=lambda a: a["createdTime"]) if c else None


def achar_clipe(arquivos, nome):
    c = [a for a in arquivos if re.fullmatch(re.escape(norma(nome)) + r"\.(mp4|mov|webm)", norma(a["name"]))]
    return max(c, key=lambda a: a["modifiedTime"]) if c else None


def diz(t): print(f"[{time.strftime('%H:%M:%S')}] {t}", flush=True)


def preparar_cena(dr, pasta, arq, nome, fator):
    """Clipe em câmera lenta. Feito uma vez e guardado no Drive; a conferência da cena fica no nome do JSON ao lado."""
    base = f"{nome}__{arq['md5Checksum'][:8]}_{str(fator).replace('.', 'p')}_{lenta.VERSAO}"
    loc = f"{W}/lentos/{base}.mp4"; prontos = {x["name"]: x for x in dr.listar(pasta)}
    if base + ".mp4" in prontos and base + ".json" in prontos:
        dr.baixar(prontos[base + ".mp4"], loc); return loc, dr.ler_json(pasta, base + ".json")[0]
    orig = dr.baixar(arq, f"{W}/lentos/{base}.orig")
    lenta.desacelerar(orig, loc, fator)
    d = {"dur": round(lenta.info(loc)[3] - 0.1, 2), "corte": conferir.barras(orig), "letras": conferir.letras(orig)}
    dr.gravar(pasta, base + ".mp4", loc, tipo="video/mp4"); dr.gravar(pasta, base + ".json", obj=d)
    return loc, d


def rodar(*a):
    r = subprocess.run([sys.executable, f"{AQUI}/montar.py", *map(str, a)], capture_output=True, text=True)
    if r.returncode: raise RuntimeError("montagem: " + r.stderr.strip()[-500:])
    return r.stdout


def montar(pj, modo, partes, saida):
    rodar(pj, modo, "quadros")
    with ThreadPoolExecutor(N) as e: list(e.map(lambda k: rodar(pj, modo, "parte", k, partes), range(partes)))
    rodar(pj, modo, "juntar", partes, saida)


def leve(v, saida, dur):
    """Cópia do Short com menos de 3,6 MB: o limite do envio pelo Chrome, usado na sessão semanal do TikTok."""
    kb = min(2500, int(3.45 * 8000 / dur) - 100); q = ["ffmpeg", "-v", "error", "-y", "-i", v, "-vf", "scale=720:1280", "-c:v", "libx264", "-preset", "slow", "-b:v", f"{kb}k", "-passlogfile", f"{W}/leve"]
    subprocess.run([*q, "-pass", "1", "-an", "-f", "null", "-"], check=True); subprocess.run([*q, "-pass", "2", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", saida], check=True)


VERSAO = 1          # suba quando a montagem mudar de aparência


def fazer(p, dr, transcrever=None, anterior=None):
    dia = int(p["dia"]); pasta = p["pastas"]; res = {"versao": 1, "dia": dia, "pedido": p["id"], "feito_em": int(time.time())}
    for d in ("lentos", "tmp"): os.makedirs(f"{W}/{d}", exist_ok=True)
    # pacote do dia: o zip mais novo que tiver o dia
    pac = None
    for z in sorted((x for x in dr.listar(pasta["pacotes"]) if x["name"].endswith(".zip")), key=lambda x: x["modifiedTime"], reverse=True):
        with zipfile.ZipFile(dr.baixar(z, f"{W}/pac.zip")) as f:
            if f"dia{dia:03d}.json" in f.namelist(): pac = json.loads(f.read(f"dia{dia:03d}.json")); break
    if not pac: return {**res, "estado": "falta", "faltam": ["roteiro e textos do dia"]}
    res.update(referencia=pac["referencia"], textos=pac["textos"])
    raiz = dr.listar(pasta["raiz"]); banco = dr.listar(pasta["banco"], 2)
    voz_a = achar_voz(raiz + (dr.listar(pasta["narracoes"]) if pasta.get("narracoes") else []), dia)
    mus_a = next((x for x in raiz if norma(x["name"]).startswith(norma(p.get("musica", "TRILHA_SUAVE_01")))), None)
    nomes = sorted({c["arquivo"] for c in pac["cenas"] + pac["cenas_short"]}); achados = {n: achar_clipe(banco, n) for n in nomes}
    falta = (["narração"] if not voz_a else []) + (["música"] if not mus_a else []) + [n for n, a in achados.items() if not a]
    if falta: return {**res, "estado": "falta", "faltam": falta}
    res["origem"] = {"voz": [voz_a["id"], voz_a["md5Checksum"]], "cenas": {n: [a["id"], a["md5Checksum"]] for n, a in achados.items()}}
    res["assinatura"] = hashlib.sha256(json.dumps([VERSAO, lenta.VERSAO, res["origem"], mus_a["md5Checksum"], {k: v for k, v in pac.items() if k != "textos"}], sort_keys=True).encode()).hexdigest()
    if anterior and anterior.get("estado") == "pronto" and anterior.get("assinatura") == res["assinatura"] and not p.get("refazer"):
        # só os textos mudaram: aproveita o vídeo
        cap = anterior["textos"]["youtube"].get("capitulos_prontos", ""); res["textos"]["youtube"]["capitulos_prontos"] = cap
        diz("vídeo igual ao já montado; atualizo só os textos"); return {**anterior, "textos": res["textos"], "pedido": p["id"], "feito_em": res["feito_em"]}
    voz = dr.baixar(voz_a, f"{W}/voz" + os.path.splitext(voz_a["name"])[1]); mus = dr.baixar(mus_a, f"{W}/musica" + os.path.splitext(mus_a["name"])[1])

    diz("transcrevendo a gravação")
    if transcrever is None: from palavras import transcrever
    ts = [transcrever(voz, "small")]; fr, av = pl.sincronizar(pac["frases"], ts, voz)
    if any(g["cob"] < 0.75 for g in fr) or av:
        diz("segunda transcrição"); ts.append(transcrever(voz, "large-v3-turbo")); fr, av = pl.sincronizar(pac["frases"], ts, voz)
    pr = pl.problemas(fr, av)
    res["sincronia"] = {"telas": len(fr), "acerto_medio": round(sum(g["cob"] for g in fr) / len(fr), 3), "segunda_transcricao": len(ts) > 1}
    if pr: return {**res, "estado": "gravacao", "problemas": pr}
    res["avisos"] = [f"Confira esta fala, a voz difere um pouco do texto: “{g['t']}”" for g in fr if g["cob"] < 0.8]

    diz(f"preparando {len(nomes)} cenas")
    fat = pac.get("camera_lenta", {})
    with ThreadPoolExecutor(N) as e: cl = dict(zip(nomes, e.map(lambda n: preparar_cena(dr, pasta["lentos"], achados[n], n, float(fat.get(n, 2.5))), nomes)))
    for n, (_, d) in cl.items():
        if d["letras"]: res["avisos"].append(f"A cena {n} mostra letras que podem ser inventadas: {', '.join(d['letras'][:4])}")
        if d["corte"] < 0.7: res["avisos"].append(f"A cena {n} tem barras pretas grandes; aproximei bastante a imagem")
    P = pl.fazer(pac, fr, {n: c for n, (c, _) in cl.items()}, voz, mus, f"{W}/tmp", {n: d for n, (_, d) in cl.items()})
    pj = f"{W}/plano.json"; json.dump(P, open(pj, "w"), ensure_ascii=False)
    med, erros = {}, []
    for modo, partes in (("completo", 16), ("short", 8)):
        diz(f"montando: {modo}"); montar(pj, modo, partes, f"{W}/{modo}.mp4")
        med[modo], e = conferir.video(f"{W}/{modo}.mp4", P, modo); erros += [f"{'Vídeo completo' if modo == 'completo' else 'Short'}: {x}" for x in e]
        for f in os.listdir(f"{W}/tmp"):
            if f.endswith((".mp4", ".wav")): os.remove(f"{W}/tmp/{f}")
    res["medidas"] = med; res["textos"]["youtube"]["capitulos_prontos"] = pl.capitulos(pac, fr, med["completo"]["duracao"]); res["plano_cenas"] = [[c["clipe"], c["em"]] for c in P["cenas"]]
    if erros: return {**res, "estado": "conferencia", "problemas": erros}
    diz("guardando no Drive")
    pd = dr.pasta(pasta["dias"], f"dia{dia:03d}")
    res["arquivos"] = {}
    for modo in ("completo", "short"):
        j = dr.gravar(pd, f"dia{dia:03d}_{modo}.mp4", f"{W}/{modo}.mp4", tipo="video/mp4"); res["arquivos"][modo] = {"id": j["id"], "md5": j["md5Checksum"]}
    leve(f"{W}/short.mp4", f"{W}/leve.mp4", med["short"]["duracao"]); dr.gravar(pd, f"dia{dia:03d}_leve.mp4", f"{W}/leve.mp4", tipo="video/mp4")
    return {**res, "estado": "pronto"}


def main():
    p = cofre.pedido("montar"); dr = Drive(p["acessos"]["drive"], os.environ.get("DRIVE_TESTE")); pd = dr.pasta(p["pastas"]["dias"], f"dia{int(p['dia']):03d}")
    reg, _ = dr.ler_json(pd, "registro.json")
    if reg and any(r.get("estado") in ("enviando", "programado", "publicado") for r in reg.get("redes", {}).values()):
        diz("este dia já tem publicação registrada; não monto de novo"); return
    try: res = fazer(p, dr, anterior=dr.ler_json(pd, "resultado.json")[0])
    except Exception as e:
        res = {"versao": 1, "dia": int(p["dia"]), "pedido": p["id"], "feito_em": int(time.time()), "estado": "falha", "problemas": [f"{type(e).__name__}: {str(e)[:300]}"]}
        if not os.environ.get("GITHUB_ACTIONS"): traceback.print_exc()
    dr.gravar(pd, "resultado.json", obj=res)
    # o registro do GitHub é público: aqui só o estado, sem texto do roteiro
    diz("resultado: " + res["estado"] + " " + json.dumps(res.get("medidas", {})))
    if res["estado"] == "falha": sys.exit(1)


if __name__ == "__main__":
    main()
