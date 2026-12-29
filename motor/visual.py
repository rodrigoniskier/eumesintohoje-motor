"""Letras, painel translúcido e colagens: a parte visual comum ao vídeo completo e ao Short."""
import os, subprocess
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FPS = 30
F_SANS = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
F_SANS_R = "/usr/share/fonts/opentype/inter/Inter-Regular.otf"
F_BOLD = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
F_SERIF_I = "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf"
if not os.path.exists(F_SERIF_I):
    F_SERIF_I = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"


def sh(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        # só o nome do programa e o erro: o registro do GitHub é público
        raise RuntimeError(f"{cmd[0]} falhou: {r.stderr[-600:]}")
    return r.stdout


def duracao(p):
    return float(sh(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p]).strip())


def _quebrar(txt, fonte, larg, draw):
    linhas, atual = [], ""
    for p in txt.split():
        prova = (atual + " " + p).strip()
        if draw.textlength(prova, font=fonte) <= larg:
            atual = prova
        else:
            linhas.append(atual); atual = p
    if atual:
        linhas.append(atual)
    return linhas


def quebrar(txt, fonte, larg, draw):
    """Quebra em linhas de tamanho parecido (sem palavra sozinha na última linha)."""
    base = melhor = _quebrar(txt, fonte, larg, draw)
    for w in range(int(larg), int(larg * 0.45), -15):
        l = _quebrar(txt, fonte, w, draw)
        if len(l) > len(base):
            break
        melhor = l
    return melhor


def camada_texto(f, larg, tam, cor=(255, 255, 255)):
    """RGBA só com o texto da frase (sem painel)."""
    tipo = f.get("tipo")
    txt = f.get("mostrar", f["t"])
    if tipo == "verso":
        fonte = ImageFont.truetype(F_SERIF_I, int(tam * 1.08))
    elif tipo in ("destaque", "pergunta"):
        fonte = ImageFont.truetype(F_BOLD, int(tam * 1.05))
    elif tipo == "ref":
        fonte = ImageFont.truetype(F_SANS, int(tam * 0.95))
    else:
        fonte = ImageFont.truetype(F_SANS, tam)
    d = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    linhas = quebrar(txt, fonte, larg, d)
    alt_l = int(fonte.size * 1.32)
    img = Image.new("RGBA", (larg, alt_l * len(linhas) + 10), (0, 0, 0, 0))
    dd = ImageDraw.Draw(img)
    sombra = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ds = ImageDraw.Draw(sombra)
    for i, l in enumerate(linhas):
        x = (larg - dd.textlength(l, font=fonte)) / 2
        ds.text((x + 2, i * alt_l + 3), l, font=fonte, fill=(0, 0, 0, 150))
        dd.text((x, i * alt_l), l, font=fonte, fill=cor + (255,))
    sombra = sombra.filter(ImageFilter.GaussianBlur(3))
    return Image.alpha_composite(sombra, img)


class Painel:
    def __init__(self, cx, cy, larg, alt, raio=36):
        self.box = (int(cx - larg / 2), int(cy - alt / 2), int(cx + larg / 2), int(cy + alt / 2))
        self.larg, self.alt = larg, alt
        m = Image.new("L", (larg, alt), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, larg - 1, alt - 1), raio, fill=255)
        self.mask = m
        borda = Image.new("RGBA", (larg, alt), (0, 0, 0, 0))
        ImageDraw.Draw(borda).rounded_rectangle((1, 1, larg - 2, alt - 2), raio, outline=(255, 255, 255, 70), width=2)
        self.borda = borda

    def aplicar(self, frame, alfa, textos):
        """frame: PIL RGB. alfa 0..1 do painel. textos: lista de (camada RGBA, opacidade)."""
        if alfa <= 0.001:
            return frame
        x0, y0, x1, y1 = self.box
        reg = frame.crop(self.box)
        vidro = reg.resize((self.larg // 6, self.alt // 6)).filter(ImageFilter.GaussianBlur(3)).resize(reg.size, Image.BILINEAR)
        tinta = Image.new("RGB", reg.size, (18, 24, 34))
        vidro = Image.blend(vidro, tinta, 0.42)
        vidro = vidro.convert("RGBA")
        vidro = Image.alpha_composite(vidro, self.borda)
        for camada, op in textos:
            if op <= 0.001:
                continue
            c = camada
            if op < 0.999:
                a = c.getchannel("A").point(lambda v: int(v * op))
                c = c.copy(); c.putalpha(a)
            px = (self.larg - c.width) // 2
            py = (self.alt - c.height) // 2
            vidro.alpha_composite(c, (px, py))
        m = self.mask.point(lambda v: int(v * alfa))
        frame.paste(vidro.convert("RGB"), (x0, y0), m)
        return frame


def colar(frame, camada, x, y, op):
    if op <= 0.001:
        return frame
    c = camada
    if op < 0.999:
        c = camada.copy(); c.putalpha(camada.getchannel("A").point(lambda v: int(v * op)))
    frame.paste(c, (int(x), int(y)), c)
    return frame


def suave(t, a, b):
    if t <= a:
        return 0.0
    if t >= b:
        return 1.0
    u = (t - a) / (b - a)
    return u * u * (3 - 2 * u)
