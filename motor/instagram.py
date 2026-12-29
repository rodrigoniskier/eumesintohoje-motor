"""Instagram: Reel publicado na hora (a interface oficial não programa). O vídeo passa por um endereço assinado e curto do GitHub."""
import os, re, time, unicodedata
from rede import chamar, Recusa

IG = "https://graph.facebook.com/v26.0"   # "login unificado": o acesso é do portfólio e alcança as contas que ele entregou ao aplicativo
GH = "https://api.github.com"


def _comeco(legenda):
    """Primeira linha da legenda, sem acento, pontuação nem maiúscula: serve para reconhecer o mesmo Reel posto por outra pessoa ou outra IA."""
    l = next((x for x in (legenda or "").splitlines() if x.strip()), ""); l = unicodedata.normalize("NFD", l.lower())
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in l if not unicodedata.combining(c))).strip()[:60]


class Instagram:
    def __init__(self, acesso, perfil, base=IG, espera=20):
        self.t, self.b, self.espera = {"Authorization": f"Bearer {acesso}"}, base, espera
        contas = chamar("Instagram", "GET", f"{base}/me/assigned_instagram_accounts", headers=self.t, params={"fields": "id,username", "limit": 100}).json().get("data", [])
        certa = [c for c in contas if c.get("username", "").lower() == perfil.lstrip("@").lower()]
        if not certa: raise Recusa("Instagram", "conta errada", f"a autorização alcança {', '.join('@' + str(c.get('username')) for c in contas) or 'nenhuma conta'}, e não {perfil}")
        self.id = certa[0]["id"]

    def ja_no_perfil(self, legenda):
        """Endereço do post recente com a mesma primeira linha, ou "". Se a lista não puder ser lida, o erro sobe e nada é publicado."""
        j = chamar("Instagram", "GET", f"{self.b}/{self.id}/media", headers=self.t, params={"fields": "id,caption,permalink", "limit": 30}).json(); c = _comeco(legenda)
        return next((x.get("permalink") or "sem endereço" for x in j.get("data", []) if c and _comeco(x.get("caption")) == c), "")

    def preparar(self, url, legenda, capa_ms):
        """Cria o recipiente e espera o Instagram processar. Ainda não publica; se falhar aqui, nada saiu e pode repetir."""
        d = {"media_type": "REELS", "video_url": url, "caption": legenda, "share_to_feed": "true", "thumb_offset": str(capa_ms), "is_ai_generated": "true"}
        c = chamar("Instagram", "POST", f"{self.b}/{self.id}/media", headers=self.t, data=d).json()["id"]
        for _ in range(45):
            j = chamar("Instagram", "GET", f"{self.b}/{c}", headers=self.t, params={"fields": "status_code,status"}).json()
            if j.get("status_code") == "FINISHED": return c
            if j.get("status_code") in ("ERROR", "EXPIRED"): raise Recusa("Instagram", j["status_code"], str(j.get("status", ""))[:200])
            time.sleep(self.espera)
        raise Recusa("Instagram", "demora", "o vídeo não terminou de processar em 15 minutos")

    def publicar(self, recipiente):
        m = chamar("Instagram", "POST", f"{self.b}/{self.id}/media_publish", headers=self.t, data={"creation_id": recipiente}, tempo=120).json()["id"]
        try: link = chamar("Instagram", "GET", f"{self.b}/{m}", headers=self.t, params={"fields": "permalink"}).json().get("permalink")
        except Recusa: link = None
        return m, link

    def situacao(self, recipiente):
        return chamar("Instagram", "GET", f"{self.b}/{recipiente}", headers=self.t, params={"fields": "status_code"}).json().get("status_code")


class Passagem:
    """Guarda o Short num rascunho de release (invisível para o público) só enquanto o Instagram o busca, e apaga em seguida."""
    def __init__(self, arq, repo=None, acesso=None, base=GH, sobe="https://uploads.github.com"):
        self.arq, self.repo, self.base, self.sobe = arq, repo or os.environ["GITHUB_REPOSITORY"], base, sobe
        self.h = {"Authorization": f"Bearer {acesso or os.environ['GITHUB_TOKEN']}", "X-GitHub-Api-Version": "2022-11-28"}

    def __enter__(self):
        self.rel = chamar("GitHub", "POST", f"{self.base}/repos/{self.repo}/releases", headers=self.h, json={"tag_name": f"passagem-{int(time.time())}", "name": "passagem temporária", "draft": True}).json()["id"]
        try:
            with open(self.arq, "rb") as f:
                a = chamar("GitHub", "POST", f"{self.sobe}/repos/{self.repo}/releases/{self.rel}/assets", headers={**self.h, "Content-Type": "video/mp4"}, params={"name": "short.mp4"}, data=f, tempo=300).json()
            r = chamar("GitHub", "GET", f"{self.base}/repos/{self.repo}/releases/assets/{a['id']}", headers={**self.h, "Accept": "application/octet-stream"}, ok=(302,), allow_redirects=False)
            u = r.headers["Location"]
            if os.environ.get("GITHUB_ACTIONS"): print(f"::add-mask::{u}", flush=True)
            return u
        except BaseException:
            self.__exit__(None, None, None); raise

    def __exit__(self, *_):
        try: chamar("GitHub", "DELETE", f"{self.base}/repos/{self.repo}/releases/{self.rel}", headers=self.h, repetir=True, ok=(204, 404))
        except Recusa: print("aviso: sobrou um rascunho de release; a limpeza da próxima execução o apaga")
