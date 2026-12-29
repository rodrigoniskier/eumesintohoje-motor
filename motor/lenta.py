"""Câmera lenta dos clipes de 8 a 10 s, para uma cena durar de 20 a 25 s.

Onde quase nada se mexe, cria quadros intermediários (minterpolate). Onde algo se mexe depressa (uma folha virando), a
invenção de quadros rasga a imagem; ali o clipe passa na velocidade normal, com os quadros originais."""
import json, os, subprocess
import numpy as np
from visual import sh, FPS

VERSAO = "v3"


def info(clipe):
    s = json.loads(sh(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,avg_frame_rate", "-show_entries",
                       "format=duration", "-of", "json", clipe]))
    a, b = s["streams"][0]["avg_frame_rate"].split("/")
    return int(s["streams"][0]["width"]), int(s["streams"][0]["height"]), int(a) / int(b), float(s["format"]["duration"])


def cinza(clipe, vf="", w=480, h=270):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", clipe, "-vf", f"{vf}scale={w}:{h},format=gray", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(np.float32)


def limpar_pontas(clipe):
    """Os clipes do gerador às vezes trazem, na primeira ou na última fração de segundo, quadros pretos ou restos da cena vizinha.
    Devolve (começo, fim) em segundos sem esses quadros."""
    _, _, fps, dur = info(clipe); q = cinza(clipe); d = np.abs(np.diff(q, axis=0)).mean((1, 2)); n = len(q); j = int(fps * 0.6)
    corte = [i for i in range(len(d)) if d[i] > 8 and d[i] > 6 * (np.median(d) + 0.3)]
    ini = [i + 1 for i in corte if i < j]; fim = [i + 1 for i in corte if i >= n - 1 - j]
    return (max(ini) / fps if ini else 0.0), (min(fim) / fps if fim else dur)


def trechos_dificeis(clipe, limiar=40, folga=0.2):
    """Tira um quadro sim, um não, pede ao ffmpeg que os invente e compara com os verdadeiros. Onde ele erra feio, a câmera lenta rasgaria."""
    _, _, fps, dur = info(clipe); r2 = "scale=640:360,"
    o = cinza(clipe, r2)
    i = cinza(clipe, f"{r2}setpts=N/{fps}/TB,select='not(mod(n,2))',setpts=N/{fps / 2}/TB,minterpolate=fps={fps}:mi_mode=mci:mc_mode=aobmc:vsbmc=1,")
    n = min(len(o), len(i)); d = np.abs(o[:n] - i[:n]); b = 15
    bl = d.reshape(n, 270 // b, b, 480 // b, b).mean((2, 4)).reshape(n, -1)
    e = np.sort(bl, 1)[:, -3:].mean(1); r = []
    for k in np.where(e > limiar)[0]:
        x, y = max(0.0, k / fps - folga), min(dur, k / fps + folga)
        if r and x <= r[-1][1] + 0.25: r[-1][1] = y
        else: r.append([x, y])
    return r, dur


def desacelerar(clipe, saida, fator):
    rap, dur = trechos_dificeis(clipe)
    pedacos = []; t, dur = limpar_pontas(clipe)
    rap = [[max(a, t), min(b, dur)] for a, b in rap if b > t + 0.25 and a < dur - 0.1]
    for a, b in rap:
        if a - t > 0.2: pedacos.append((t, a, fator))
        else: a = t
        pedacos.append((a, b, 1.0)); t = b
    if dur - t > 0.2: pedacos.append((t, dur, fator))
    if sum(b - a for a, b, f in pedacos if f == 1.0) > 0.7 * dur: pedacos = [(pedacos[0][0], dur, fator)]      # quase tudo difícil (câmera na mão): interpola tudo
    fc = [f"[0:v]split={len(pedacos)}" + "".join(f"[i{k}]" for k in range(len(pedacos)))]
    for k, (a, b, f) in enumerate(pedacos):
        x = f"[i{k}]trim={a:.3f}:{b:.3f},setpts={f}*(PTS-STARTPTS)"
        x += f",minterpolate=fps={FPS}:mi_mode=mci:mc_mode=aobmc:vsbmc=1" if f > 1.01 else f",fps={FPS}"
        fc.append(x + f",setsar=1,format=yuv420p[o{k}]")
    fc.append("".join(f"[o{k}]" for k in range(len(pedacos))) + f"concat=n={len(pedacos)}:v=1[v]")
    sh(["ffmpeg", "-v", "error", "-y", "-i", clipe, "-filter_complex", ";".join(fc), "-map", "[v]", "-an", "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "16", saida + ".tmp.mp4"])
    os.rename(saida + ".tmp.mp4", saida)
    return [(round(float(a), 2), round(float(b), 2)) for a, b in rap]
