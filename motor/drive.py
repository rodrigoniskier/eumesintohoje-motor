"""Google Drive: só lê as pastas do canal e só grava ou apaga dentro da pasta do motor."""
import hashlib, json, os, time
from rede import chamar, Recusa

API = "https://www.googleapis.com/drive/v3/files"
UP = "https://www.googleapis.com/upload/drive/v3/files"
CAMPOS = "id,name,mimeType,size,md5Checksum,modifiedTime,createdTime,parents"
PASTA = "application/vnd.google-apps.folder"


class Drive:
    def __init__(self, acesso, base=None):
        self.h = {"Authorization": f"Bearer {acesso}"}
        self.api, self.up = (f"{base}/drive/v3/files", f"{base}/upload/drive/v3/files") if base else (API, UP)

    def listar(self, pasta, fundo=0):
        r, pag = [], None
        while True:
            p = {"q": f"'{pasta}' in parents and trashed=false", "fields": f"nextPageToken,files({CAMPOS})", "pageSize": 1000}
            if pag: p["pageToken"] = pag
            j = chamar("Drive", "GET", self.api, headers=self.h, params=p).json()
            r += j.get("files", []); pag = j.get("nextPageToken")
            if not pag: break
        if fundo:
            for x in [x for x in r if x["mimeType"] == PASTA]: r += self.listar(x["id"], fundo - 1)
        return r

    def pasta(self, pai, nome):
        for x in self.listar(pai):
            if x["name"] == nome and x["mimeType"] == PASTA: return x["id"]
        return chamar("Drive", "POST", self.api, headers=self.h, params={"fields": "id"}, json={"name": nome, "mimeType": PASTA, "parents": [pai]}).json()["id"]

    def baixar(self, arq, destino):
        r = chamar("Drive", "GET", f"{self.api}/{arq['id']}", headers=self.h, params={"alt": "media"}, tempo=300, stream=True)
        h = hashlib.md5()
        with open(destino, "wb") as f:
            for b in r.iter_content(1 << 20): f.write(b); h.update(b)
        if arq.get("md5Checksum") and h.hexdigest() != arq["md5Checksum"]: raise Recusa("Drive", "incompleto", "o arquivo chegou diferente do original")
        return destino

    def ler_json(self, pasta, nome):
        c = sorted((x for x in self.listar(pasta) if x["name"] == nome), key=lambda x: x["modifiedTime"])
        return (chamar("Drive", "GET", f"{self.api}/{c[-1]['id']}", headers=self.h, params={"alt": "media"}).json(), c[-1]["id"]) if c else (None, None)

    def gravar(self, pasta, nome, caminho=None, obj=None, tipo="application/octet-stream"):
        """Cria ou substitui o arquivo de mesmo nome na pasta. Repetir não duplica: a segunda vez substitui."""
        for n in range(4):
            try: return self._gravar(pasta, nome, caminho, obj, tipo)
            except Recusa as e:
                if n == 3 or (isinstance(e.status, int) and e.status < 500 and e.status != 429): raise
                time.sleep(2 ** n)

    def _gravar(self, pasta, nome, caminho, obj, tipo):
        c = [x for x in self.listar(pasta) if x["name"] == nome]
        meta = {"name": nome}; url, met = (f"{self.up}/{c[0]['id']}", "PATCH") if c else (self.up, "POST")
        if not c: meta["parents"] = [pasta]
        dados = json.dumps(obj, ensure_ascii=False, indent=1).encode() if obj is not None else None
        tipo = "application/json" if obj is not None else tipo
        tam = len(dados) if dados is not None else os.path.getsize(caminho)
        r = chamar("Drive", met, url, headers={**self.h, "X-Upload-Content-Type": tipo, "X-Upload-Content-Length": str(tam)}, params={"uploadType": "resumable", "fields": CAMPOS}, json=meta, repetir=True)
        with (open(caminho, "rb") if dados is None else _mem(dados)) as f:
            j = chamar("Drive", "PUT", r.headers["Location"], data=f, headers={"Content-Type": tipo, "Content-Length": str(tam)}, tempo=600).json()
        for x in c[1:]: self.lixeira(x["id"])
        return j

    def lixeira(self, id_): chamar("Drive", "PATCH", f"{self.api}/{id_}", headers=self.h, json={"trashed": True}, repetir=True)


def _mem(b):
    import io
    return io.BytesIO(b)
