#!/usr/bin/env python3
"""Cria um dia inventado (texto, voz sintética e imagens geradas por fórmula) para testar a montagem sem material de ninguém."""
import json, os, subprocess, sys, wave, zipfile
S = sys.argv[1]; os.makedirs(S + "/clipes", exist_ok=True)
F = [("Você já perdeu a chave de casa bem na hora de sair?", "pergunta", "gancho", "G0"), ("A pressa costuma esconder as coisas simples de quem mais precisa delas.", "texto", "s1", "G1"),
     ("Manual do teste, página doze.", "ref", None, "V"), ("Quem guarda a chave no mesmo lugar encontra a chave no mesmo lugar.", "verso", None, None),
     ("O segredo não é ter boa memória, é ter um gancho perto da porta.", "texto", "s2", "G2"), ("Agora respire fundo e conte até três comigo.", "texto", None, "G3"),
     ("Um gancho vale mais do que dez lembretes.", "destaque", "s3", "G4"), ("Vamos parar um minuto em silêncio.", "oracao", None, "OR"), ("Que a casa fique em ordem e a cabeça também.", "oracao", None, None),
     ("Para praticar hoje: escolha um lugar fixo para a chave.", "pratica", None, "G5"), ("Conte nos comentários onde você achou a sua.", "pratica", None, "C"), ("Amanhã a gente fala da carteira.", "final", None, "G6")]
subprocess.run([sys.executable, "-m", "piper.download_voices", "pt_BR-faber-medium", "--data-dir", S], check=True, stdout=subprocess.DEVNULL)
from piper import PiperVoice
v = PiperVoice.load(f"{S}/pt_BR-faber-medium.onnx"); w = wave.open(f"{S}/dia01.wav", "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(v.config.sample_rate)
sil = lambda s: w.writeframes(b"\0\0" * int(v.config.sample_rate * s)); sil(0.8)
for t, *_ in F:
    for c in v.synthesize(t): w.writeframes(c.audio_int16_bytes)
    sil(0.7)
w.close()
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=220:d=150,tremolo=f=0.3:d=0.6,volume=0.3", S + "/musica.mp3"], check=True)
fig = {"a": "mandelbrot=s=1280x720:r=24", "b": "gradients=s=1280x720:r=24:speed=0.02:c0=orange:c1=navy", "c": "life=s=320x180:r=24:mold=10:life_color=#88aaff:death_color=#223355,scale=1280:720:flags=bicubic,gblur=8", "d": "gradients=s=1280x720:r=24:speed=0.01:c0=green:c1=yellow"}
nome = lambda k, f: f"cena_gen_teste_{k}_01_{f}"
for k, x in fig.items():
    for f in ("16x9", "9x16"): subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", x + (",transpose=1" if f == "9x16" else ""), "-t", "8", "-pix_fmt", "yuv420p", f"{S}/clipes/{nome(k, f)}.mp4"], check=True)
fr = [{k: v for k, v in zip(("t", "tipo", "short", "g"), x) if v} for x in F]; fr[2]["mostrar"] = "Manual 12"
tx = {"youtube": {"titulo": "t", "descricao": "d", "capitulos": []}, "short": {}, "instagram": {}, "tiktok": {}, "blog": {}}
pac = {"versao": 1, "dia": 1, "referencia": "Manual 12", "frases": fr, "textos": tx, "camera_lenta": {}, "cenas": [{"fala": i, "arquivo": nome(k, "16x9")} for i, k in ((0, "a"), (2, "b"), (4, "c"), (6, "a"), (7, "d"), (9, "b"), (10, "d"))],
       "cenas_short": [{"fala": 0, "arquivo": nome("a", "9x16")}, {"fala": 4, "arquivo": nome("c", "9x16")}]}
with zipfile.ZipFile(S + "/pacotes.zip", "w") as z: z.writestr("dia001.json", json.dumps(pac, ensure_ascii=False))
