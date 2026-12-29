#!/usr/bin/env python3
"""Montagem por cenas: vídeo completo 16:9 e Short 9:16, a partir do plano do dia.

Uso: python3 montar.py plano.json completo|short quadros | parte K N | juntar N saida.mp4 | amostra t1,t2 saida.png
Rode "quadros" antes das partes: ela extrai as imagens dos clipes uma vez só.
"""
import json, math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import visual as m
from visual import suave, colar, camada_texto, Painel, FPS

P = json.load(open(sys.argv[1]))
MODO = sys.argv[2]
TMP = P["tmp"]


def quadros(clipe):
    """Pasta e quantidade de quadros do clipe (já em câmera lenta). Quem extrai é a ação "quadros", uma vez, antes das partes."""
    d = os.path.join(TMP, "q_" + clipe)
    if not os.path.isdir(d):
        x = f"{d}.{os.getpid()}"
        os.makedirs(x)
        m.sh(["ffmpeg", "-v", "error", "-y", "-i", P["clipes"][clipe], "-r", str(FPS), "-q:v", "2", x + "/%04d.jpg"])
        os.rename(x, d)
    return d, len(os.listdir(d))


_cache = {}


def ler(clipe, i):
    if clipe not in _cache:
        _cache[clipe] = [quadros(clipe), None, None]
    (d, n), k, img = _cache[clipe]
    i = max(0, min(i, n - 1))
    if k != i:
        img = Image.open(f"{d}/{i + 1:04d}.jpg").convert("RGB")
        _cache[clipe][1:] = [i, img]
    return img


def cena(c, t, W, H):
    """Quadro da cena c no tempo t (contado do início da cena). Toca o trecho; depois segura a última imagem com zoom lento."""
    a, b = c["trecho"]
    n = quadros(c["clipe"])[1] if c["clipe"] not in _cache else _cache[c["clipe"]][0][1]
    u = a + t
    img = ler(c["clipe"], int(min(u, b, (n - 1) / FPS) * FPS))
    if c.get("desfoque"):                  # suaviza letras inventadas em páginas de Bíblia geradas por IA
        img = img.filter(ImageFilter.GaussianBlur(c["desfoque"]))
    z = c.get("zoom", 1.0) * (1 + c.get("ritmo", 0.0022) * max(0, t if c.get("sempre") else u - b))
    fx, fy = c.get("foco", [0.5, 0.42])
    w0, h0 = img.size
    esc = min(w0 / W, h0 / H) / z          # tamanho da janela no original
    w, h = W * esc, H * esc
    x = min(max(fx * w0 - w / 2, 0), w0 - w)
    y = min(max(fy * h0 - h / 2, 0), h0 - h)
    return img.resize((W, H), Image.BICUBIC, box=(x, y, x + w, y + h))


def encaixar(cenas, T, CF):
    """Se o trecho escolhido é mais curto que o tempo na tela, usa mais do próprio clipe (primeiro depois, então antes) para a imagem não ficar parada.
    "fixo": true no plano mantém o trecho exato."""
    for i, c in enumerate(cenas):
        dur = (cenas[i + 1]["T"] if i + 1 < len(cenas) else T) - c["T"] + (CF / 2 if i else 0) + (CF / 2 if i + 1 < len(cenas) else 0)
        a, b = c["trecho"]; total = quadros(c["clipe"])[1] / FPS
        if b - a < dur and not c.get("fixo"):
            b = min(total, a + dur); c["trecho"] = [max(0, min(a, b - dur)), b]
    return cenas


def base_em(t, cenas, W, H, CF):
    k = max(i for i, c in enumerate(cenas) if c["T"] - CF / 2 <= t or i == 0)
    ini = lambda i: cenas[i]["T"] - (CF / 2 if i else 0)
    img = cena(cenas[k], t - ini(k), W, H)
    if k and t < cenas[k]["T"] + CF / 2:
        u = suave(t, cenas[k]["T"] - CF / 2, cenas[k]["T"] + CF / 2)
        img = Image.blend(cena(cenas[k - 1], t - ini(k - 1), W, H), img, u)
    return img


def preparar_completo():
    W, H = 1920, 1080
    fs = [dict(f) for f in P["frases"]]
    V0 = 0.6
    off = V0 - fs[0]["ini"]
    for f in fs:
        f["I"], f["F"] = f["ini"] + off, f["fim"] + off
    fim = fs[-1]["F"]; T = fim + 10.0
    tX = P["cena_final_em"] + off
    cenas = encaixar([dict(c, T=max(0, c["em"] + off)) for c in P["cenas"]], T, 1.0)
    painel = Painel(W / 2, H * 0.775, 1340, 320)
    cam = [camada_texto(f, 1180, 50) for f in fs]
    leg = [camada_texto(f, 1500, 42) for f in fs]
    gancho = camada_texto({"t": P["gancho"], "tipo": "pergunta"}, 1600, P.get("gancho_tam", 104))
    c1 = camada_texto({"t": "Como você se sente hoje?", "tipo": "pergunta"}, 620, 72)
    c2 = camada_texto({"t": "Livro “Como você se sente hoje?”  ·  @eumesintohoje"}, 620, 38, (235, 235, 235))
    lado = P.get("cartao_lado", "esquerda")
    g = np.clip(1 - np.linspace(0, 1, W) / 0.55, 0, 1) ** 1.4
    if lado == "direita":
        g = g[::-1]
    sombra = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sombra.putalpha(Image.fromarray(np.tile((g * 165).astype(np.uint8), (H, 1))))
    xc = 70 if lado == "esquerda" else W - 70 - 620
    faixa = Image.new("RGBA", (W, 200), (0, 0, 0, 0))
    ImageDraw.Draw(faixa).rectangle((0, 20, W, 180), fill=(0, 0, 0, 120))
    faixa = faixa.filter(ImageFilter.GaussianBlur(16))
    # trechos com painel: sequências de frases sem "legenda"
    blocos, atual = [], None
    for i, f in enumerate(fs):
        if i == 0 or f.get("legenda") or f["I"] >= tX - 0.05:
            atual = None; continue
        if atual is None:
            atual = [f["I"] - 0.75, 0]; blocos.append(atual)
        prox = fs[i + 1]["I"] if i + 1 < len(fs) else f["F"]
        atual[1] = min(prox - 0.45, f["F"] + 1.2) if i + 1 < len(fs) and (fs[i + 1].get("legenda") or fs[i + 1]["I"] >= tX - 0.05) else prox

    def q(t):
        img = base_em(t, cenas, W, H, 1.0)
        gg = suave(t, -0.4, 0.0) * (1 - suave(t, fs[1]["I"] - 0.95, fs[1]["I"] - 0.55))
        if gg > 0:
            img = colar(img, faixa, 0, H * 0.74 - 30, gg)
            img = colar(img, gancho, (W - 1600) / 2, H * 0.74, gg)
        i = max((k for k, f in enumerate(fs) if f["I"] - 0.15 <= t), default=0)
        alfa = max((suave(t, a, a + 0.6) * (1 - suave(t, b, b + 0.45)) for a, b in blocos), default=0)
        if alfa > 0:
            tx = []
            f = fs[i]
            if i and not f.get("legenda") and f["I"] < tX - 0.05:
                op = suave(t, f["I"] - 0.15, f["I"] + 0.25)
                tx.append((cam[i], op))
                ant = fs[i - 1]
                if op < 1 and i > 1 and not ant.get("legenda"):
                    tx.append((cam[i - 1], 1 - op))
            elif i and f.get("legenda"):
                pass
            img = painel.aplicar(img, alfa, tx)
        f = fs[i]
        if i and (f.get("legenda") or f["I"] >= tX - 0.05):
            prox_leg = i + 1 < len(fs) and (fs[i + 1].get("legenda") or fs[i + 1]["I"] >= tX - 0.05)
            sai = fs[i + 1]["I"] - 0.15 if prox_leg else f["F"] + 0.35
            op = suave(t, f["I"] - 0.15, f["I"] + 0.2) * (1 - suave(t, sai - (0.2 if prox_leg else 0), sai + (0 if prox_leg else 0.4)))
            img = colar(img, faixa, 0, H - 225, op)
            img = colar(img, leg[i], (W - 1500) / 2, H - 125 - leg[i].height / 2, op)
        u = suave(t, fim + 1.0, fim + 2.0) * (1 - suave(t, T - 1.6, T - 0.6))
        if u > 0:
            y0 = (H - c1.height - c2.height - 18) / 2
            img = colar(img, sombra, 0, 0, u)
            img = colar(img, c1, xc, y0, u)
            img = colar(img, c2, xc, y0 + c1.height + 18, u)
        luz = 1 - suave(t, T - 1.2, T)
        return img if luz >= 1 else Image.blend(Image.new("RGB", (W, H)), img, luz)

    fala0 = fs[0]["ini"]
    voz = (f"[1:a]aformat=sample_rates=48000:channel_layouts=mono,{P['limpeza']},"
           f"atrim=start={fala0 - 0.3:.2f}:end={fs[-1]['fim'] + 0.4:.2f},asetpts=N/SR/TB,afade=t=in:d=0.1,"
           f"adelay={int((V0 - 0.3) * 1000)}:all=1,loudnorm=I=-16:TP=-2,aformat=channel_layouts=stereo[voz]")
    return W, H, T, q, voz, {"T": round(T, 2), "fim_fala": round(fim, 2), "cena_final": round(tX, 2),
                             "cenas": [(c["clipe"], round(c["T"], 2)) for c in cenas]}


def preparar_short():
    W, H = 1080, 1920
    pos, cortes, fs = 0.35, [], []
    for f in P["short"]:
        a, b = f["ini"] - 0.10, f["fim"] + 0.16
        g = dict(f, I=pos + 0.10, F=pos + 0.10 + f["fim"] - f["ini"])
        cortes.append((a, b, pos)); fs.append(g)
        pos += b - a + f.get("depois", 0.12)
    fim = fs[-1]["F"]; T = fim + 4.0
    cenas = [dict(c, T=0 if c["frase"] == 0 else fs[c["frase"]]["I"] - 0.25) for c in P["cenas_short"]]
    encaixar(cenas, T, 0.6)
    painel = Painel(W / 2, H * 0.69, 960, 400, 40)
    # frases com o mesmo "tela" mostram o texto inteiro de uma vez
    telas = []
    for f in fs:
        if telas and telas[-1]["t"] == f["tela"]:
            telas[-1]["F"] = f["F"]
        else:
            telas.append({"t": f["tela"], "I": f["I"], "F": f["F"], "tipo": f.get("tipo", "texto")})
    cam = [camada_texto(x, 850, 56) for x in telas]
    gancho = camada_texto({"t": P["gancho"], "tipo": "pergunta"}, 960, P.get("gancho_tam_short", 112))
    cta1 = camada_texto({"t": "Vídeo completo no canal", "tipo": "texto"}, 960, 54)
    cta2 = camada_texto({"t": "@eumesintohoje", "tipo": "destaque"}, 960, 80)

    def fundo(alt, op):
        i = Image.new("RGBA", (W, alt), (0, 0, 0, 0))
        ImageDraw.Draw(i).rectangle((0, 40, W, alt - 40), fill=(0, 0, 0, op))
        return i.filter(ImageFilter.GaussianBlur(26))
    fg, fc = fundo(gancho.height + 150, 120), fundo(cta1.height + cta2.height + 160, 130)
    p0 = telas[1]["I"]
    gy = P.get("gancho_y_short", 0.60)      # altura do texto do gancho no Short (0.60 = embaixo; 0.10 = no alto)

    def q(t):
        img = base_em(t, cenas, W, H, 0.6)
        g = suave(t, -0.4, 0.0) * (1 - suave(t, p0 - 0.45, p0 - 0.2))
        if g > 0:
            img = colar(img, fg, 0, H * gy - 75, g)
            img = colar(img, gancho, (W - 960) / 2, H * gy, g)
        alfa = suave(t, p0 - 0.3, p0 + 0.05) * (1 - suave(t, fim + 0.4, fim + 0.8))
        if alfa > 0:
            i = max((k for k, x in enumerate(telas) if x["I"] - 0.12 <= t), default=0)
            tx = []
            if i:
                op = suave(t, telas[i]["I"] - 0.12, telas[i]["I"] + 0.18)
                tx.append((cam[i], op))
                if op < 1 and i > 1:
                    tx.append((cam[i - 1], 1 - op))
            img = painel.aplicar(img, alfa, tx)
        c = suave(t, fim + 0.7, fim + 1.1)
        if c > 0:
            img = colar(img, fc, 0, H * 0.58 - 80, c)
            img = colar(img, cta1, (W - 960) / 2, H * 0.58, c)
            img = colar(img, cta2, (W - 960) / 2, H * 0.58 + cta1.height + 10, c)
        luz = 1 - suave(t, T - 0.6, T)
        return img if luz >= 1 else Image.blend(Image.new("RGB", (W, H)), img, luz)

    ps = [f"[1:a]aformat=sample_rates=48000:channel_layouts=mono,{P['limpeza']},asplit={len(cortes)}" + "".join(f"[x{k}]" for k in range(len(cortes)))]
    for k, (a, b, p) in enumerate(cortes):
        ps.append(f"[x{k}]atrim={a:.3f}:{b:.3f},asetpts=N/SR/TB,afade=t=in:d=0.04,afade=t=out:st={b - a - 0.07:.3f}:d=0.07,adelay={int(p * 1000)}:all=1[p{k}]")
    voz = ";".join(ps) + ";" + "".join(f"[p{k}]" for k in range(len(cortes))) + (
        f"amix=inputs={len(cortes)}:normalize=0,loudnorm=I=-16:TP=-2,aformat=sample_rates=48000:channel_layouts=stereo[voz]")
    return W, H, T, q, voz, {"T": round(T, 2), "fim_fala": round(fim, 2), "telas": [(x["t"][:30], round(x["I"], 2)) for x in telas]}


def lufs(arq):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", arq, "-vn", "-af", "ebur128=framelog=quiet", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float([l for l in r.splitlines() if l.strip().startswith("I:")][-1].split()[1])


def mixar(saida, mudo, voz, T, fim):
    """Voz em -16 LUFS; música em -26 nas pausas e cerca de 10 dB abaixo disso sob a fala, até o fim do vídeo
    (o montar.py antigo deixava os segundos finais sem música); no fim, tudo vai a -14 LUFS com ganho fixo,
    para a música não crescer sozinha na pausa da oração."""
    w = lambda n: f"{TMP}/{MODO}_{n}.wav"
    voz = voz.replace("loudnorm=I=-16:TP=-2", "acompressor=threshold=-22dB:ratio=2.5:attack=8:release=160:knee=6")
    m.sh(["ffmpeg", "-v", "error", "-y", "-i", mudo, "-i", P["voz"], "-filter_complex", voz.replace("[voz]", f",apad=whole_dur={T:.2f}[voz]"),
          "-map", "[voz]", "-c:a", "pcm_f32le", w("voz")])
    gv, gm = -16 - lufs(w("voz")), -26 - lufs(P["musica"])
    dm = m.duracao(P["musica"])
    if T <= dm - 14:
        mus = f"[1:a]atrim=0:{T:.2f}"
    else:   # emenda antes do final da faixa, embaixo da fala
        mus = f"[1:a]asetpts=PTS-STARTPTS,atrim=0:{dm - 14:.2f}[ma];[2:a]atrim=60:{dm - 14:.2f},asetpts=PTS-STARTPTS[mb];[ma][mb]acrossfade=d=6:c1=qsin:c2=qsin,atrim=0:{T:.2f}"
    fc = (f"[0:a]volume={gv:.2f}dB,alimiter=limit=0.7:level=false:attack=3:release=60,asplit[v1][v2];"
          f"{mus},aformat=sample_rates=48000:channel_layouts=stereo,"
          f"volume='pow(10,({gm:.2f}+6*min(1,max(0,(t-{fim + 0.4:.2f})/2)))/20)':eval=frame,afade=t=in:d=1.2,afade=t=out:st={T - 3.5:.2f}:d=3.5[m];"
          f"[m][v1]sidechaincompress=threshold=0.03:ratio=3.2:attack=60:release=900[md];"
          f"[md][v2]amix=inputs=2:normalize=0:duration=longest,atrim=0:{T:.2f}[a]")
    m.sh(["ffmpeg", "-v", "error", "-y", "-i", w("voz"), "-i", P["musica"], "-i", P["musica"], "-filter_complex", fc, "-map", "[a]", "-c:a", "pcm_f32le", w("mix")])
    g = -14 - lufs(w("mix"))
    m.sh(["ffmpeg", "-v", "error", "-y", "-i", mudo, "-i", w("mix"), "-filter_complex", f"[1:a]volume={g:.2f}dB,alimiter=limit=0.82:level=false:attack=3:release=60[a]",
          "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", saida])


def main():
    prep = preparar_completo if MODO == "completo" else preparar_short
    acao = sys.argv[3]
    if acao == "quadros":
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(os.cpu_count()) as e: list(e.map(quadros, {c["clipe"] for c in P["cenas"] + P["cenas_short"]}))
        return
    if acao == "amostra":
        W, H, T, q, voz, rel = prep()
        print(json.dumps(rel, ensure_ascii=False))
        ts = [float(x) for x in sys.argv[4].split(",")]
        w = 640 if MODO == "completo" else 300
        cols = 4 if MODO == "completo" else 8
        im = [q(t).resize((w, w * H // W), Image.LANCZOS) for t in ts]
        o = Image.new("RGB", (w * cols, im[0].height * math.ceil(len(im) / cols)))
        for k, x in enumerate(im):
            o.paste(x, (k % cols * w, k // cols * im[0].height))
        o.save(sys.argv[5])
    elif acao == "parte":
        k, n = int(sys.argv[4]), int(sys.argv[5])
        W, H, T, q, voz, rel = prep()
        N = int(T * FPS); a, b = N * k // n, N * (k + 1) // n
        out = f"{TMP}/{MODO}_{k:02d}.mp4"
        enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                                "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-threads", "1", "-pix_fmt", "yuv420p", out + ".tmp.mp4"],
                               stdin=subprocess.PIPE)
        for i in range(a, b):
            enc.stdin.write(q(i / FPS).tobytes())
        enc.stdin.close()
        if enc.wait():
            sys.exit("codificação falhou")
        os.rename(out + ".tmp.mp4", out); print("ok", k, b - a, flush=True)
    elif acao == "juntar":
        n = int(sys.argv[4])
        W, H, T, q, voz, rel = prep()
        lista = f"{TMP}/{MODO}.txt"
        open(lista, "w").write("".join(f"file '{TMP}/{MODO}_{k:02d}.mp4'\n" for k in range(n)))
        mudo = f"{TMP}/{MODO}_mudo.mp4"
        m.sh(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lista, "-c", "copy", mudo])
        mixar(sys.argv[5], mudo, voz, T, rel["fim_fala"])
        print(json.dumps(rel, ensure_ascii=False))


if __name__ == "__main__":
    main()
