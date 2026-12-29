"""Conferência automática: das cenas (barras pretas, letras inventadas) e do vídeo pronto (formato, volume, preto, silêncio, sincronia)."""
import json, os, re, subprocess, tempfile
import numpy as np
from lenta import cinza


# ---------- cenas ----------

def barras(clipe):
    """Fração útil da imagem (1.0 = sem barras). Barra = faixa toda preta na borda com um degrau de luz logo depois."""
    q = cinza(clipe, "fps=3,"); pior = 1.0
    for f in q:
        if f.mean() < 4: continue
        for g in (f, f.T):
            n = len(g); mx, md = g.max(1), g.mean(1); lados = []
            for v, w in ((mx, md), (mx[::-1], md[::-1])):
                k = 0
                while k < n // 3 and v[k] <= 8: k += 1
                lados.append(k if k >= max(2, n * 0.008) and w[min(n - 1, k + 2)] > 7 else 0)
            pior = min(pior, 1 - 2 * max(lados) / n)
    return round(pior, 3)


def letras(clipe):
    """Palavras legíveis e grandes que o gerador inventou: devolve a lista (vazia = nada)."""
    from rapidocr_onnxruntime import RapidOCR
    o = letras.o = getattr(letras, "o", None) or RapidOCR(); achadas = []
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", clipe, "-vf", "fps=0.4", "-frames:v", "4", d + "/%d.png"], check=True)
        for f in sorted(os.listdir(d)):
            r, _ = o(f"{d}/{f}")
            for b, t, p in r or []:
                if float(p) > 0.75 and b[2][1] - b[0][1] >= 24 and len(re.sub(r"[^A-Za-zÀ-ú]", "", t)) > 2: achadas.append(t.strip())
    return sorted(set(achadas))


# ---------- vídeo pronto ----------

def _ff(*a): return subprocess.run(["ffmpeg", "-hide_banner", *a], capture_output=True, text=True).stderr


def _env(a, sr=8000):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", a, "-ac", "1", "-ar", str(sr), "-af", "highpass=f=250,lowpass=f=3000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(r, np.float32); n = sr // 100; k = len(x) // n
    return np.log(np.sqrt((x[:k * n].reshape(k, n) ** 2).mean(1)) + 1e-3)


def video(v, P, modo):
    """Mede o vídeo e devolve (medidas, erros). Erro impede a aprovação."""
    i = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", v], capture_output=True, text=True, check=True).stdout)
    s = next(x for x in i["streams"] if x["codec_type"] == "video"); d = float(i["format"]["duration"]); som = [x for x in i["streams"] if x["codec_type"] == "audio"]
    M, E = {"largura": s["width"], "altura": s["height"], "duracao": round(d, 1), "mb": round(int(i["format"]["size"]) / 1e6, 1)}, []
    if (s["width"], s["height"]) != ((1920, 1080) if modo == "completo" else (1080, 1920)): E.append("tamanho da imagem errado")
    if s["avg_frame_rate"] != "30/1": E.append("quadros por segundo diferentes de 30")
    if not som: return M, E + ["vídeo sem som"]
    if abs(float(som[0].get("duration", d)) - d) > 0.5: E.append("som e imagem com durações diferentes")
    e = _ff("-i", v, "-vn", "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-")
    M["volume"] = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", e)[-1]); M["pico"] = float(re.findall(r"Peak:\s+(-?[\d.]+)", e)[-1])
    if abs(M["volume"] + 14) > 1.0: E.append("volume fora de -14 LUFS")
    if M["pico"] > -0.5: E.append("som estourando")
    e = _ff("-i", v, "-vf", "scale=320:-1,blackdetect=d=0.3:pix_th=0.08", "-af", "silencedetect=n=-55dB:d=0.7", "-f", "null", "-")
    if any(float(a) < d - 2 for a in re.findall(r"black_start:([\d.]+)", e)): E.append("tela preta no meio do vídeo")
    if any(float(a) < d - 2.5 for a in re.findall(r"silence_start: (-?[\d.]+)", e)): E.append("trecho sem som no meio do vídeo")
    A, B = _env(v), _env(P["voz"])
    if modo == "completo": fr = [(f["ini"], f["fim"], f["ini"] + 0.6 - P["frases"][0]["ini"]) for f in P["frases"]]
    else:
        pos, fr = 0.35, []
        for f in P["short"]: fr.append((f["ini"], f["fim"], pos + 0.10)); pos += f["fim"] - f["ini"] + 0.26 + f.get("depois", 0.12)
    D = []
    for a, b, t in fr:
        ref = B[int(a * 100):int(b * 100)]; z = int(t * 100)
        if len(ref) < 60: continue
        c = {o: np.corrcoef(ref, A[z + o:z + o + len(ref)])[0, 1] for o in range(-60, 61) if z + o >= 0 and z + o + len(ref) <= len(A)}
        D.append(max(c, key=c.get) / 100)
    M["falas_medidas"] = len(D); M["desvio_voz"] = round(float(np.median(np.abs(D))), 2); M["pior_desvio"] = round(float(np.abs(D).max()), 2)
    if M["pior_desvio"] > 0.25: E.append("voz fora de sincronia em alguma fala")
    if modo != "completo" and d > 175: E.append("Short com mais de 3 minutos")
    return M, E
