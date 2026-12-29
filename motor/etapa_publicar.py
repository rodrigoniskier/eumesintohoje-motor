#!/usr/bin/env python3
"""Etapas 3 e 4: programa no YouTube, no blog e no TikTok, publica no Instagram na hora, segura e confere.

Regras que nada aqui contorna:
- só sai o que foi aprovado: o pedido traz a impressão digital dos arquivos que o professor viu; se algo mudou, para;
- antes de enviar, grava no Drive que vai enviar; depois, grava o código que a rede devolveu. Se a resposta se perder, não repete às cegas;
- confere o canal, o blog e o perfil antes de cada envio."""
import datetime as dt, json, os, re, subprocess, sys, time
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI)
import cofre
from blogger import Blogger
from drive import Drive
from instagram import Instagram, Passagem
from rede import Recusa
from tiktok import TikTok
from youtube import YouTube

W = os.environ.get("MOTOR_TRABALHO", "/tmp/motor"); FUSO = dt.timezone(dt.timedelta(hours=-3))      # Fortaleza não tem horário de verão


def diz(t): print(f"[{time.strftime('%H:%M:%S')}] {t}", flush=True)
def agora(): return dt.datetime.now(FUSO)
def quando(data, hora): return dt.datetime.strptime(f"{data} {hora}", "%Y-%m-%d %H:%M").replace(tzinfo=FUSO)


def tags(textos):
    t = [x for x in (textos["blog"] or {"marcadores": []})["marcadores"] if not x.startswith("Dia ")] + ["devocional diário", "oração", "bíblia", "versículo do dia", "como você se sente hoje"]
    r = []
    for x in t + re.findall(r"#(\w+)", textos["youtube"]["descricao"]):
        if x.lower() not in [y.lower() for y in r]: r.append(x)
    return r[:15]


class Dia:
    """Um dia no Drive: o vídeo aprovado, os textos e o registro de cada rede."""
    def __init__(self, dr, pastas, dia):
        self.dr, self.n = dr, int(dia); self.pasta = dr.pasta(pastas["dias"], f"dia{self.n:03d}")
        self.arqs = {x["name"]: x for x in dr.listar(self.pasta)}
        self.reg = dr.ler_json(self.pasta, "registro.json")[0] or {"versao": 1, "dia": self.n, "redes": {}}

    def anotar(self, rede, **k):
        novo = {**self.reg, "redes": {**self.reg["redes"], rede: {**self.r(rede), **k, "em": agora().isoformat(timespec="seconds")}}}
        self.dr.gravar(self.pasta, "registro.json", obj=novo); self.reg = novo          # só vale depois de gravado

    def r(self, rede): return self.reg["redes"].get(rede, {})

    def conferir_aprovacao(self, ap, videos=("completo", "short")):
        res = self.arqs.get("resultado.json")
        if not res or res["md5Checksum"] != ap["resultado"]: raise Recusa("Motor", "mudou", "os textos mudaram depois da sua aprovação")
        self.res = self.dr.ler_json(self.pasta, "resultado.json")[0]
        if self.res["estado"] != "pronto": raise Recusa("Motor", "não pronto", "este dia não está pronto")
        for m in videos:
            a = self.arqs.get(f"dia{self.n:03d}_{m}.mp4")
            if not a or a["md5Checksum"] != ap[m] or ap[m] != self.res["arquivos"][m]["md5"]: raise Recusa("Motor", "mudou", "o vídeo mudou depois da sua aprovação")

    def video(self, m):
        c = f"{W}/{self.n:03d}_{m}.mp4"
        if not os.path.exists(c): self.dr.baixar(self.arqs[f"dia{self.n:03d}_{m}.mp4"], c)
        return c


def capa(video, saida):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "1.5", "-i", video, "-frames:v", "1", "-vf", "scale=1280:720", "-q:v", "3", saida], check=True); return saida


def no_youtube(d, yt, rede, m, titulo, descricao, em, teste):
    md5 = d.res["arquivos"][m]["md5"]; r = d.r(rede); chave = "teste_" + rede if teste else rede; r = d.r(chave)
    if r.get("estado") in ("programado", "publicado", "teste"): diz(f"{chave}: já feito"); return r["id"]
    if r.get("estado") in ("enviando", "conferir"):
        d.anotar(chave, estado="conferir", problema="a resposta do YouTube se perdeu no envio anterior; confira no Studio antes de repetir"); raise Recusa("YouTube", "dúvida", "o envio anterior ficou sem resposta")
    if r.get("estado") == "segurado" and r.get("md5") == md5:
        yt.reprogramar(r["id"], em); d.anotar(chave, estado="programado", para=em); return r["id"]
    d.anotar(chave, estado="enviando", md5=md5, para=em)
    try: id_ = yt.enviar(d.video(m), titulo, descricao, tags(d.res["textos"]), None if teste else em)
    except Recusa as e:
        certo = isinstance(e.status, int) and 400 <= e.status < 500          # recusa clara: nada foi criado
        d.anotar(chave, estado="recusado" if certo else "conferir", problema=str(e)); raise
    d.anotar(chave, estado="teste" if teste else "programado", id=id_, link=f"https://youtu.be/{id_}")
    v = yt.ler(id_); s = (v or {}).get("status", {})
    if not teste and s.get("publishAt", "")[:16] != dt.datetime.fromisoformat(em).astimezone(dt.timezone.utc).isoformat()[:16]:
        d.anotar(chave, aviso="o YouTube não confirmou o horário; confira no Studio")
    if m == "completo":
        try: yt.capa(id_, capa(d.video(m), f"{W}/capa.jpg"))
        except (Recusa, subprocess.CalledProcessError) as e: d.anotar(chave, aviso=f"a capa própria não entrou: {str(e)[:150]}")
    return id_


def publicar(p, dr, bases):
    d = Dia(dr, p["pastas"], p["dia"]); d.conferir_aprovacao(p["aprovado"], ("completo", "short") if set(p["redes"]) & {"youtube", "blog"} else ("short",)); tx = d.res["textos"]; teste = p.get("modo") == "teste"; ac = p["acessos"]; alvo = p["alvo"]
    h = p.get("horas", {}); em = quando(p["data"], h.get("youtube", "06:00")); redes = p["redes"]; erros = []
    if not teste and set(redes) & {"youtube", "blog"} and em < agora() + dt.timedelta(minutes=20): raise Recusa("Motor", "tarde", "a hora de publicar já passou; escolha outra data")

    def tenta(rede, f):
        try: f()
        except (Recusa, KeyError) as e: erros.append(f"{rede}: {e}"); diz(f"{rede}: não saiu")

    if "youtube" in redes:
        def f():
            yt = YouTube(ac["youtube"], **bases.get("youtube", {})); yt.conferir_canal(alvo["canal"]); y = tx["youtube"]; pre = "TESTE PRIVADO · " if teste else ""
            desc = y["descricao"] + ("\n\n" + y["capitulos_prontos"] if y.get("capitulos_prontos") else "")
            no_youtube(d, yt, "youtube", "completo", (pre + y["titulo"])[:100], desc, em.isoformat(), teste)
            no_youtube(d, yt, "short", "short", (pre + tx["short"]["titulo"])[:100], tx["short"]["descricao"], em.isoformat(), teste)
        tenta("YouTube", f)
    if "blog" in redes:
        def f():
            r = d.r("teste_blog" if teste else "blog"); chave = "teste_blog" if teste else "blog"; bq = quando(p["data"], h.get("blog", "06:10")).isoformat()
            if r.get("estado") in ("programado", "publicado", "teste"): return
            if not tx["blog"]: d.anotar(chave, estado="sem_texto"); return          # o vídeo não espera o blog
            b = Blogger(ac["blogger"], alvo["blog"], **bases.get("blogger", {})); vid = d.r("teste_youtube" if teste else "youtube").get("id")
            if not vid: raise Recusa("Blogger", "espera", "o post precisa do código do vídeo completo, que ainda não subiu")
            html = re.sub(r"<!-- VIDEO_ID_DIA_\d+[^>]*-->\s*", "", tx["blog"]["html"]); html = re.sub(r"VIDEO_ID_DIA_\d+", vid, html)
            if "LINK_DO_FORMULARIO_PRIVADO" in html:
                if not p.get("formulario"): raise Recusa("Blogger", "falta", "o endereço do formulário de oração nos ajustes do painel")
                html = html.replace("LINK_DO_FORMULARIO_PRIVADO", p["formulario"])
            # rascunho é invisível: se a resposta se perder aqui, sobra no máximo um rascunho
            id_ = r.get("id") or b.rascunho(tx["blog"]["titulo"], html, tx["blog"]["marcadores"]); d.anotar(chave, estado="rascunho", id=id_)
            if teste: d.anotar(chave, estado="teste"); return
            j = b.programar(id_, bq); d.anotar(chave, estado="programado", para=bq, link=j.get("url"))
        tenta("Blog", f)
    if "instagram" in redes:
        def f():
            r = d.r("teste_instagram" if teste else "instagram")
            if r.get("estado") in ("publicado", "teste"): return
            ig = Instagram(ac["instagram"], alvo["perfil"], **bases.get("instagram", {})); ja = ig.ja_no_perfil(tx["instagram"]["legenda"])      # antes de qualquer envio: outra mão pode ter posto o mesmo Reel
            if ja and not teste: d.anotar("instagram", estado="publicado", link=ja if ja.startswith("http") else None, aviso="já estava no perfil; o motor não publicou outro"); return
            if r.get("estado") == "enviando" and r.get("recipiente"):
                s = ig.situacao(r["recipiente"])
                if s == "PUBLISHED": d.anotar("instagram", estado="publicado", aviso="confirmado na segunda consulta"); return
                if s != "FINISHED": d.anotar("instagram", estado="conferir", problema="o envio anterior ficou sem resposta"); raise Recusa("Instagram", "dúvida", "confira no aplicativo antes de repetir")
            leg, cur = tx["instagram"]["legenda"], tx["instagram"].get("hashtags_curtas"); curta = re.sub(r"(\n#[^\n]+)$", "\n" + cur, leg) if cur else leg
            if p.get("hashtags") == "curtas": leg = curta
            with Passagem(d.video("short"), **bases.get("passagem", {})) as url:
                try: c = ig.preparar(url, leg, 1500)
                except Recusa as e:          # a rede vem baixando o limite de hashtags; nada foi publicado ainda
                    if "hashtag" not in e.motivo.lower() or leg == curta: raise
                    c = ig.preparar(url, curta, 1500); d.anotar("teste_instagram" if teste else "instagram", aviso="saiu com 5 hashtags, porque a rede recusou 30")
            if teste: d.anotar("teste_instagram", estado="teste", aviso="o Instagram aceitou o vídeo e a legenda; nada foi publicado"); return      # o recipiente vence sozinho em 24 horas
            d.anotar("instagram", estado="enviando", recipiente=c)
            try: m, link = ig.publicar(c)
            except Recusa as e:
                certo = isinstance(e.status, int) and 400 <= e.status < 500
                d.anotar("instagram", estado="recusado" if certo else "conferir", problema=str(e)); raise
            d.anotar("instagram", estado="publicado", id=m, link=link)
        tenta("Instagram", f)
    if "tiktok" in redes:
        def f():
            chave = "teste_tiktok" if teste else "tiktok"; r = d.r(chave)
            if r.get("estado") in ("programado", "publicado", "teste"): return
            if r.get("estado") in ("enviando", "conferir"):
                d.anotar(chave, estado="conferir", problema="a resposta do Buffer se perdeu no envio anterior; confira a fila no site dele antes de repetir"); raise Recusa("TikTok", "dúvida", "o envio anterior ficou sem resposta")
            tk = TikTok(ac["tiktok"], alvo["perfil"], **bases.get("tiktok", {})); v = tk.enviar_arquivo(d.video("short"))
            tq = max(quando(p["data"], h.get("tiktok", "06:00")), agora() + dt.timedelta(minutes=10)); d.anotar(chave, estado="enviando", para=tq.isoformat())
            try: id_ = tk.programar(v, tx["tiktok"]["legenda"], tq.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), 1500, rascunho=teste)
            except Recusa as e:
                certo = isinstance(e.status, int) and 400 <= e.status < 500
                d.anotar(chave, estado="recusado" if certo else "conferir", problema=str(e)); raise
            d.anotar(chave, estado="teste" if teste else "programado", id=id_, problema="", **({"aviso": "ficou em rascunho no Buffer; nada foi publicado"} if teste else {}))
        tenta("TikTok", f)
    if erros: d.anotar("motor", estado="erro", problema=" | ".join(erros)[:900])
    elif d.r("motor"): d.anotar("motor", estado="ok", problema="")
    return erros


def segurar(p, dr, bases):
    """Parar tudo: tira a data do que está programado. Não apaga nada."""
    erros = []; ac = p["acessos"]
    for n in p["dias"]:
        d = Dia(dr, p["pastas"], n)
        for rede in ("youtube", "short", "blog"):
            r = d.r(rede)
            if r.get("estado") != "programado": continue
            try:
                s = YouTube(ac["youtube"], **bases.get("youtube", {})).reprogramar(r["id"], None) if rede != "blog" else Blogger(ac["blogger"], p["alvo"]["blog"], **bases.get("blogger", {})).segurar(r["id"])
                d.anotar(rede, estado=s, para=None)
            except (Recusa, KeyError) as e: erros.append(f"dia {n}, {rede}: {e}"); d.anotar(rede, problema=str(e))
        if d.r("tiktok").get("estado") == "programado":
            try: TikTok(ac["tiktok"], p["alvo"]["perfil"], **bases.get("tiktok", {})).tirar(d.r("tiktok")["id"]); d.anotar("tiktok", estado="segurado", id=None, para=None)
            except (Recusa, KeyError) as e: erros.append(f"dia {n}, tiktok: {e}"); d.anotar("tiktok", problema=str(e))
    return erros


def verificar(p, dr, bases):
    """Uma vez por dia: confirma o que saiu e, 14 dias depois, manda para a lixeira do Drive só os vídeos que o motor criou."""
    erros = []; ac = p["acessos"]
    for n in p["dias"]:
        d = Dia(dr, p["pastas"], n)
        for rede in ("youtube", "short", "blog"):
            r = d.r(rede)
            if r.get("estado") != "programado" or dt.datetime.fromisoformat(r["para"]) > agora() - dt.timedelta(minutes=5): continue
            try:
                if rede != "blog":
                    v = YouTube(ac["youtube"], **bases.get("youtube", {})).ler(r["id"]); saiu = bool(v) and v["status"]["privacyStatus"] == "public"
                else: saiu = Blogger(ac["blogger"], p["alvo"]["blog"], **bases.get("blogger", {}))._p("GET", f"/{r['id']}", params={"view": "ADMIN"}).get("status") == "LIVE"
                if saiu: d.anotar(rede, estado="publicado")
                else: erros.append(f"dia {n}, {rede}: não saiu na hora marcada"); d.anotar(rede, problema="não saiu na hora marcada")
            except (Recusa, KeyError) as e: erros.append(f"dia {n}, {rede}: {e}")
        r = d.r("tiktok")
        if r.get("estado") == "programado" and dt.datetime.fromisoformat(r["para"]) < agora() - dt.timedelta(minutes=5):
            try:
                x = TikTok(ac["tiktok"], p["alvo"]["perfil"], **bases.get("tiktok", {})).ler(r["id"])
                if x["status"] == "sent": d.anotar("tiktok", estado="publicado", link=x.get("externalLink"), problema="")
                elif x["status"] == "error": m = str((x.get("error") or {}).get("message", ""))[:200]; erros.append(f"dia {n}, tiktok: {m}"); d.anotar("tiktok", estado="recusado", problema=m)
                else: erros.append(f"dia {n}, tiktok: não saiu na hora marcada")
            except (Recusa, KeyError) as e: erros.append(f"dia {n}, tiktok: {e}")
        fim = [x for x in d.reg["redes"].values() if x.get("estado") == "publicado"]
        if p.get("limpar_depois_de") and not d.reg.get("limpo") and len(fim) >= 2 and all(x.get("estado") in ("publicado", "ok", "teste", "sem_texto") for x in d.reg["redes"].values()) \
                and max(dt.datetime.fromisoformat(x["em"]) for x in fim) < agora() - dt.timedelta(days=int(p["limpar_depois_de"])):
            for a in d.arqs.values():
                if re.fullmatch(rf"dia{d.n:03d}_(completo|short|leve)\.mp4", a["name"]): dr.lixeira(a["id"])
            d.reg["limpo"] = agora().date().isoformat(); dr.gravar(d.pasta, "registro.json", obj=d.reg)
    return erros


def main():
    acao = sys.argv[1]; p = cofre.pedido(acao); os.makedirs(W, exist_ok=True); t = json.loads(os.environ.get("BASES_TESTE", "{}")); dr = Drive(p["acessos"]["drive"], t.get("drive"))
    try: erros = {"publicar": publicar, "segurar": segurar, "verificar": verificar}[acao](p, dr, t)
    except Recusa as e: erros = [str(e)]
    if erros and "dia" in p:
        d = Dia(dr, p["pastas"], p["dia"])
        if d.r("motor").get("problema") != " | ".join(erros)[:900]: d.anotar("motor", estado="erro", problema=" | ".join(erros)[:900])
    diz(f"{acao}: " + ("tudo certo" if not erros else f"{len(erros)} problema(s); o painel mostra quais")); sys.exit(1 if erros else 0)


if __name__ == "__main__":
    main()
