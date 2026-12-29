"""YouTube: envio programado do vídeo completo e do Short, com selo de conteúdo sintético."""
import os
from rede import chamar, Recusa

G = "https://www.googleapis.com"


class YouTube:
    def __init__(self, acesso, base=G): self.h, self.b = {"Authorization": f"Bearer {acesso}"}, base

    def conferir_canal(self, arroba):
        it = chamar("YouTube", "GET", f"{self.b}/youtube/v3/channels", headers=self.h, params={"part": "snippet", "mine": "true"}).json().get("items", [])
        achou = [x["snippet"].get("customUrl", "").lower() for x in it]
        if achou != [arroba.lower()]: raise Recusa("YouTube", "conta errada", f"a autorização é do canal {', '.join(achou) or 'nenhum'}, e não de {arroba}")

    def _status(self, publicar_em):
        s = {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True, "embeddable": True}
        if publicar_em: s["publishAt"] = publicar_em
        return s

    def enviar(self, arq, titulo, descricao, tags, publicar_em):
        """publicar_em=None: fica privado (envio de teste). Nunca envia como público direto."""
        corpo = {"snippet": {"title": titulo, "description": descricao, "tags": tags, "categoryId": "22", "defaultLanguage": "pt-BR", "defaultAudioLanguage": "pt-BR"},
                 "status": self._status(publicar_em)}
        tam = os.path.getsize(arq)
        r = chamar("YouTube", "POST", f"{self.b}/upload/youtube/v3/videos", headers={**self.h, "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(tam)},
                   params={"uploadType": "resumable", "part": "snippet,status", "notifySubscribers": "true"}, json=corpo, repetir=True)
        sessao = r.headers["Location"]; pos = 0; erros = 0
        with open(arq, "rb") as f:
            while True:
                # a sessão de envio lembra o que já chegou: continuar de onde parou não cria outro vídeo
                f.seek(pos); bloco = f.read(16 << 20)
                try:
                    r = chamar("YouTube", "PUT", sessao, data=bloco, headers={"Content-Range": f"bytes {pos}-{pos + len(bloco) - 1}/{tam}"}, ok=(200, 201, 308), tempo=600)
                except Recusa as e:
                    erros += 1
                    if erros > 4 or (isinstance(e.status, int) and e.status < 500): raise
                    r = chamar("YouTube", "PUT", sessao, headers={"Content-Range": f"bytes */{tam}"}, ok=(200, 201, 308), repetir=True)
                if r.status_code in (200, 201): return r.json()["id"]
                pos = int(r.headers["Range"].split("-")[1]) + 1 if "Range" in r.headers else 0

    def ler(self, id_):
        it = chamar("YouTube", "GET", f"{self.b}/youtube/v3/videos", headers=self.h, params={"part": "snippet,status,processingDetails", "id": id_}).json().get("items", [])
        return it[0] if it else None

    def reprogramar(self, id_, publicar_em):
        """publicar_em=None segura: tira a data e deixa privado."""
        v = self.ler(id_)
        if not v: raise Recusa("YouTube", 404, "o vídeo não existe mais")
        if v["status"]["privacyStatus"] == "public": return "publicado"
        chamar("YouTube", "PUT", f"{self.b}/youtube/v3/videos", headers=self.h, params={"part": "status"}, json={"id": id_, "status": self._status(publicar_em)}, repetir=True)
        return "programado" if publicar_em else "segurado"

    def capa(self, id_, imagem):
        with open(imagem, "rb") as f:
            chamar("YouTube", "POST", f"{self.b}/upload/youtube/v3/thumbnails/set", headers={**self.h, "Content-Type": "image/jpeg"}, params={"videoId": id_}, data=f.read(), repetir=True)
