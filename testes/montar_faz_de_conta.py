"""Responde a um pedido de montagem do painel com um dia pronto de mentira (para testar painel e motor juntos)."""
import json, os, subprocess, sys, tempfile
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, R + "/motor")
import cofre
from drive import Drive
_a = cofre.abrir; cofre.abrir = lambda a, b: _a(a, b, float(os.environ["AGORA"])) if "AGORA" in os.environ else _a(a, b); p = cofre.pedido("montar"); dr = Drive(p["acessos"]["drive"], os.environ["DRIVE_TESTE"]); n = int(p["dia"]); d = dr.pasta(p["pastas"]["dias"], f"dia{n:03d}"); arq = {}
v = tempfile.mktemp(suffix=".mp4"); subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x0000{n:02d}:s=1280x720:d=2", v], check=True)
for m in ("completo", "short", "leve"):
    open(v, "ab").write(m.encode()); j = dr.gravar(d, f"dia{n:03d}_{m}.mp4", v); arq[m] = {"id": j["id"], "md5": j["md5Checksum"]}
t = {"youtube": {"titulo": f"Dia {n}", "descricao": "d #paz", "capitulos_prontos": ""}, "short": {"titulo": "s", "descricao": "d"}, "instagram": {"legenda": "l\n#a #b"}, "tiktok": {"legenda": "tt"},
     "blog": {"titulo": f"Dia {n}", "marcadores": ["Ansiedade"], "html": "<iframe src='VIDEO_ID_DIA_007'></iframe><a href='LINK_DO_FORMULARIO_PRIVADO'>x</a>"}}
dr.gravar(d, "resultado.json", obj={"versao": 1, "dia": n, "pedido": p["id"], "estado": os.environ.get("ESTADO", "pronto"), "problemas": ["Não achei na gravação: “x”"], "avisos": [], "textos": t, "arquivos": arq, "medidas": {}})
