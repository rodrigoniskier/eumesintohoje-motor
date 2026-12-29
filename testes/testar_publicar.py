#!/usr/bin/env python3
"""Publicação, segurar e conferir contra as contas simuladas, com respostas perdidas de propósito."""
import datetime as dt, json, os, subprocess, sys, tempfile
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [R + "/motor", R + "/testes"]
os.environ["MOTOR_TRABALHO"] = tempfile.mkdtemp(); os.environ["GITHUB_REPOSITORY"] = "x/y"; os.environ["GITHUB_TOKEN"] = "t"
import cofre, etapa_publicar as ep
from drive import Drive
from rede import Recusa
from servidor_falso import Mundo, servidor

ok = 0
def certo(nome, cond):
    global ok; assert cond, nome; ok += 1; print("  ok", nome)

mp4 = os.environ["MOTOR_TRABALHO"] + "/v.mp4"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1920x1080:d=2:r=30", "-pix_fmt", "yuv420p", mp4], check=True); BYTES = open(mp4, "rb").read()
AMANHA = (ep.agora() + dt.timedelta(days=1)).date().isoformat()
TX = {"youtube": {"titulo": "Título do dia", "descricao": "Texto.\n\n#devocional #paz", "capitulos_prontos": "0:00 a\n0:20 b\n0:44 c"}, "short": {"titulo": "Curto #shorts", "descricao": "d"},
      "instagram": {"legenda": "Legenda\n\n#a #b #c", "hashtags_curtas": "#a"}, "tiktok": {"legenda": "t"},
      "blog": {"titulo": "Dia 7", "marcadores": ["Ansiedade", "Dia 7"], "html": "<!-- VIDEO_ID_DIA_007: trocar -->\n<iframe src='https://www.youtube.com/embed/VIDEO_ID_DIA_007'></iframe><a href=\"LINK_DO_FORMULARIO_PRIVADO\">f</a>"}}

def cena(dia=7):
    m = Mundo(); s, base = servidor(m); raiz = m.pasta(None, "dias"); d = m.pasta(raiz, f"dia{dia:03d}")
    ids = {k: m.por(d, f"dia{dia:03d}_{k}.mp4", BYTES + k.encode()) for k in ("completo", "short")}
    res = {"estado": "pronto", "textos": TX, "arquivos": {k: {"id": i, "md5": m.arq[i]["md5Checksum"]} for k, i in ids.items()}}
    r = m.por(d, "resultado.json", json.dumps(res).encode())
    p = {"acao": "publicar", "dia": dia, "data": AMANHA, "redes": ["youtube", "blog"], "pastas": {"dias": raiz}, "formulario": "https://forms.example/f", "acessos": {k: "acesso-" + k for k in ("drive", "youtube", "blogger", "instagram")},
         "alvo": {"canal": "@eumesintohoje", "blog": "https://eumesintohoje.blogspot.com/", "perfil": "@eumesintohoje"}, "aprovado": {"resultado": m.arq[r]["md5Checksum"], **{k: res["arquivos"][k]["md5"] for k in ids}}}
    b = {"youtube": {"base": base}, "blogger": {"base": base}, "instagram": {"base": base + "/ig", "espera": 0}, "passagem": {"base": base, "sobe": base}}
    for f in os.listdir(os.environ["MOTOR_TRABALHO"]):
        if f.startswith("007"): os.remove(os.environ["MOTOR_TRABALHO"] + "/" + f)
    reg = lambda: json.loads(m.ler(d, "registro.json") or b"{}").get("redes", {})
    return m, Drive("x", base), p, b, reg, d

def recusa(f, trecho):
    try: f()
    except Recusa as e: return trecho in str(e)
    return False

print("programar"); m, dr, p, b, reg, d = cena()
certo("sem erro", ep.publicar(p, dr, b) == []); vs = list(m.videos.values())
certo("dois vídeos privados com data das 6h", len(vs) == 2 and all(v["status"]["privacyStatus"] == "private" and v["status"]["publishAt"] == f"{AMANHA}T06:00:00-03:00" for v in vs))
certo("selo de conteúdo sintético e não infantil", all(v["status"]["containsSyntheticMedia"] is True and v["status"]["selfDeclaredMadeForKids"] is False for v in vs))
certo("arquivo inteiro e capítulos", vs[0]["tam"] == len(BYTES) + 8 and "0:20 b" in vs[0]["snippet"]["description"] and vs[0].get("capa"))
po = list(m.posts.values())[0]; certo("post com o vídeo e o formulário, 6h10", po["status"] == "SCHEDULED" and po["published"].endswith("T06:10:00-03:00") and vs[0]["id"] in po["content"] and "forms.example" in po["content"] and "VIDEO_ID" not in po["content"])
certo("repetir não duplica", ep.publicar(p, dr, b) == [] and len(m.videos) == 2 and len(m.posts) == 1)
print("parar tudo"); certo("segura os três", ep.segurar({**p, "dias": [7]}, dr, b) == [] and all("publishAt" not in v["status"] for v in m.videos.values()) and po["status"] == "DRAFT")
certo("religar usa os mesmos envios", ep.publicar(p, dr, b) == [] and len(m.videos) == 2 and len(m.posts) == 1 and all("publishAt" in v["status"] for v in m.videos.values()) and list(m.posts.values())[0]["status"] == "SCHEDULED")
print("aprovação"); m, dr, p, b, reg, d = cena(); m.por(d, "x", b"x"); i = next(a["id"] for a in m.arq.values() if a["name"] == "dia007_short.mp4"); m.por(None, None, BYTES + b"outro", id_=i)
certo("vídeo trocado depois do sim não sai", recusa(lambda: ep.publicar(p, dr, b), "o vídeo mudou") and not m.videos)
m, dr, p, b, reg, d = cena(); p["aprovado"]["resultado"] = "0"; certo("texto trocado depois do sim não sai", recusa(lambda: ep.publicar(p, dr, b), "os textos mudaram"))
m, dr, p, b, reg, d = cena(); p["data"] = ep.agora().date().isoformat() if ep.agora().hour >= 6 else (ep.agora() - dt.timedelta(days=1)).date().isoformat(); certo("hora passada não vira publicação imediata", recusa(lambda: ep.publicar(p, dr, b), "já passou") and not m.videos)
print("conta errada"); m, dr, p, b, reg, d = cena(); m.canal = "@ouvindoeseguindo"; e = ep.publicar(p, dr, b); certo("canal do CFW é recusado", not m.videos and not m.posts and "conta errada" in e[0])
m, dr, p, b, reg, d = cena(); m.perfil = "rodrigo_niskier"; p["redes"] = ["instagram"]; e = ep.publicar(p, dr, b); certo("perfil pessoal é recusado", not m.midias and "conta errada" in e[0])
print("quedas"); m, dr, p, b, reg, d = cena(); m.falhas = [("POST", "/upload/drive", "antes", 403)]
ep.publicar(p, dr, b); certo("sem registro gravado nada é enviado", len(m.videos) == 0)
ep.publicar(p, dr, b); certo("e na vez seguinte sai", len(m.videos) == 2)
m, dr, p, b, reg, d = cena(); orig = ep.YouTube.enviar
def perde(self, *a): orig(self, *a); raise Recusa("YouTube", "nada", "ReadTimeout")
ep.YouTube.enviar = perde; e = ep.publicar(p, dr, b); ep.YouTube.enviar = orig
certo("resposta perdida vira conferir", reg()["youtube"]["estado"] == "conferir" and len(m.videos) == 1)
ep.publicar(p, dr, b); certo("e não envia de novo", len(m.videos) == 1)
m, dr, p, b, reg, d = cena(); m.falhas = [("PUT", "/sessao/", "antes", 503), ("PUT", "/sessao/", "depois", None)]
ep.publicar(p, dr, b); certo("falha passageira do Drive não duplica nem para", len(m.videos) == 2 and reg()["blog"]["estado"] == "programado" and sum(a["name"] == "registro.json" and not a["trashed"] for a in m.arq.values()) == 1)
print("Instagram"); m, dr, p, b, reg, d = cena(); p["redes"] = ["instagram"]; certo("publica uma vez", ep.publicar(p, dr, b) == [] and len(m.midias) == 1); x = list(m.midias.values())[0]
certo("Reel com selo de IA e capa", x["is_ai_generated"] == "true" and x["media_type"] == "REELS" and x["thumb_offset"] == "1500" and not m.rel)
ep.publicar(p, dr, b); certo("repetir não duplica", len(m.midias) == 1)
m, dr, p, b, reg, d = cena(); p["redes"] = ["instagram"]; m.falhas = [("POST", "media_publish", "depois", None)]; e = ep.publicar(p, dr, b)
certo("resposta perdida fica em dúvida", reg()["instagram"]["estado"] == "conferir" and len(m.midias) == 1)
r = json.loads(m.ler(d, "registro.json")); r["redes"]["instagram"]["estado"] = "enviando"; dr.gravar(d, "registro.json", obj=r); ep.publicar(p, dr, b); certo("e é confirmada sem publicar de novo", reg()["instagram"]["estado"] == "publicado" and len(m.midias) == 1)
m, dr, p, b, reg, d = cena(); p["redes"] = ["instagram"]; p["hashtags"] = "curtas"; ep.publicar(p, dr, b); certo("hashtags curtas", list(m.midias.values())[0]["caption"].endswith("\n\n#a"))
m, dr, p, b, reg, d = cena(); r = json.loads(m.ler(d, "resultado.json")); r["textos"]["blog"] = None; j = dr.gravar(d, "resultado.json", obj=r); p["aprovado"]["resultado"] = j["md5Checksum"]
certo("sem texto de blog, o vídeo sai e o blog fica de fora", ep.publicar(p, dr, b) == [] and len(m.videos) == 2 and not m.posts and reg()["blog"]["estado"] == "sem_texto")
print("teste privado"); m, dr, p, b, reg, d = cena(); p["modo"] = "teste"; certo("sobe privado, sem data, blog em rascunho", ep.publicar(p, dr, b) == [] and all("publishAt" not in v["status"] and v["snippet"]["title"].startswith("TESTE PRIVADO") for v in m.videos.values()) and list(m.posts.values())[0]["status"] == "DRAFT")
p["redes"] = ["instagram"]; certo("no Instagram só prepara", ep.publicar(p, dr, b) == [] and len(m.recip) == 1 and not m.midias and reg()["teste_instagram"]["estado"] == "teste" and "instagram" not in reg() and not m.rel)
p["modo"] = "valer"; certo("depois do teste, o Reel de verdade sai uma vez", ep.publicar(p, dr, b) == [] and len(m.midias) == 1 and reg()["instagram"]["estado"] == "publicado"); p["redes"] = ["youtube", "blog"]
certo("depois do teste, o envio de verdade é outro", ep.publicar(p, dr, b) == [] and len(m.videos) == 4)
print("conferir e limpar"); r = json.loads(m.ler(d, "registro.json")); velho = (ep.agora() - dt.timedelta(days=20)).isoformat()
for k in ("youtube", "short", "blog"): r["redes"][k].update(para=velho)
dr.gravar(d, "registro.json", obj=r); e = ep.verificar({**p, "dias": [7], "limpar_depois_de": 14}, dr, b); certo("avisa o que não saiu", len(e) == 3)
for v in m.videos.values(): v["status"]["privacyStatus"] = "public"
for v in m.posts.values(): v["status"] = "LIVE"
certo("confirma o que saiu", ep.verificar({**p, "dias": [7], "limpar_depois_de": 14}, dr, b) == [] and reg()["youtube"]["estado"] == "publicado" and m.ler(d, "dia007_completo.mp4"))
r = json.loads(m.ler(d, "registro.json")); [x.update(em=velho) for x in r["redes"].values()]; dr.gravar(d, "registro.json", obj=r); ep.verificar({**p, "dias": [7], "limpar_depois_de": 14}, dr, b)
certo("14 dias depois tira só os vídeos dele", m.ler(d, "dia007_completo.mp4") is None and m.ler(d, "resultado.json") and m.ler(d, "x") is None)
print("Reel que já está no perfil"); m, dr, p, b, reg, d = cena(); p["redes"] = ["instagram"]; m.midias["9"] = {"caption": "LEGENDA!\n\noutro fim"}
certo("posto por outra mão: não publica outro", ep.publicar(p, dr, b) == [] and len(m.midias) == 1 and not m.recip and reg()["instagram"]["estado"] == "publicado" and "já estava" in reg()["instagram"]["aviso"])
m, dr, p, b, reg, d = cena(); p["redes"] = ["instagram"]; m.falhas = [("GET", "/77/media", "antes", 403)]; e = ep.publicar(p, dr, b); certo("perfil que não dá para ler: não publica", bool(e) and not m.midias and not m.recip)
print("só o Reel"); m, dr, p, b, reg, d = cena(); p["redes"] = ["instagram"]; m.arq = {k: v for k, v in m.arq.items() if v["name"] != "dia007_completo.mp4"}; p["aprovado"].pop("completo"); certo("sai sem o vídeo completo na pasta", ep.publicar(p, dr, b) == [] and len(m.midias) == 1)
m, dr, p, b, reg, d = cena(); p["redes"] = ["instagram"]; p["aprovado"]["short"] = "0"; certo("mas nunca com outro vídeo", recusa(lambda: ep.publicar(p, dr, b), "o vídeo mudou") and not m.midias)
print("cofre"); import base64; k = base64.b64encode(b"k" * 32).decode(); import time; o = {"feito_em": time.time(), "acao": "montar", "acessos": {"drive": "ya29.çã"}}; t = cofre.lacrar(o, k); certo("abre", cofre.abrir(t, k) == o and "ya29" not in t)
def falha(f):
    try: f(); return False
    except ValueError: return True
certo("recusa chave errada, texto mexido e pedido velho", falha(lambda: cofre.abrir(t, base64.b64encode(b"z" * 32).decode())) and falha(lambda: cofre.abrir(t[:-6] + "AAAA==", k)) and falha(lambda: cofre.abrir(t, k, time.time() + 4000)))
print(ok, "conferências certas")
