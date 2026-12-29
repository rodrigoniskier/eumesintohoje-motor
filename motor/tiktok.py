"""TikTok pelo Buffer. O TikTok não aprova aplicativo feito para a própria conta e só deixa os não aprovados postarem em modo privado;
o Buffer é aplicativo aprovado, tem API no plano gratuito (até 10 posts programados por canal) e publica sozinho, com o selo de IA."""
import base64, os, time
from rede import chamar, Recusa

API, SOBE = "https://api.buffer.com", "https://uploads.buffer.com"
CRIAR = """mutation($i: CreatePostInput!) { createPost(input: $i) { __typename ... on PostActionSuccess { post { id status dueAt } } ... on MutationError { message } } }"""


class TikTok:
    def __init__(self, chave, perfil, base=API, sobe=SOBE, espera=5):
        self.h, self.b, self.sobe, self.espera = {"Authorization": f"Bearer {chave}"}, base, sobe, espera
        vistos = []
        for o in self._q("query { account { organizations { id } } }")["account"]["organizations"]:
            for c in self._q("query($i: ChannelsInput!) { channels(input: $i) { id name service isDisconnected isLocked } }", {"organizationId": o["id"]})["channels"]:
                if c["service"] != "tiktok": continue
                vistos.append("@" + str(c["name"]).lstrip("@"))
                if vistos[-1].lower() != perfil.lower(): continue
                if c.get("isDisconnected") or c.get("isLocked"): raise Recusa("TikTok", "desligado", f"a conta {perfil} precisa ser reconectada no site do Buffer")
                self.org, self.canal = o["id"], c["id"]; return
        raise Recusa("TikTok", "conta errada", f"o Buffer alcança {', '.join(vistos) or 'nenhuma conta do TikTok'}, e não {perfil}")

    def _q(self, texto, i=None, repetir=True):
        j = chamar("Buffer", "POST", self.b, repetir=repetir, headers=self.h, json={"query": texto, **({"variables": {"i": i}} if i else {})}).json()
        if j.get("errors"): raise Recusa("Buffer", "erro", str(j["errors"][0].get("message", ""))[:250])
        return j["data"]

    def enviar_arquivo(self, arq):
        """Sobe o vídeo. Arquivo sem post some do Buffer em 7 dias, então repetir aqui não duplica nada."""
        c = lambda t: base64.b64encode(t.encode()).decode()
        with open(arq, "rb") as f:
            a = chamar("Buffer", "POST", f"{self.sobe}/uploads", tempo=600, data=f, headers={**self.h, "Tus-Resumable": "1.0.0", "Content-Type": "application/offset+octet-stream",
                "Upload-Length": str(os.path.getsize(arq)), "Upload-Metadata": f"filename {c('video.mp4')},organizationId {c(self.org)}"}).json()
        s, t = a.get("status", "processing"), self.espera
        for _ in range(12):
            if s == "ready": return a["id"]
            if s == "failed": break
            time.sleep(t); t = min(t * 2, 60)
            n = self._q("query($i: AssetsInput!) { assets(input: $i) { edges { node { id status } } } }", {"organizationId": self.org, "ids": [a["id"]]})["assets"]["edges"]
            s = n[0]["node"]["status"] if n else "processing"
        raise Recusa("Buffer", "vídeo", "o arquivo não terminou de ser processado")

    def programar(self, video, legenda, em, capa_ms, rascunho=False):
        """Uma tentativa só: se a resposta se perder, o motor marca dúvida em vez de repetir."""
        i = {"channelId": self.canal, "text": legenda, "schedulingType": "automatic", "mode": "customScheduled", "dueAt": em, "needsApproval": False, "saveToDraft": rascunho,
             "assets": [{"video": {"id": video, "metadata": {"thumbnailOffset": capa_ms}}}], "metadata": {"tiktok": {"isAiGenerated": True}}}
        try: r = self._q(CRIAR, i, repetir=False)["createPost"]
        except Recusa as e:
            if e.status == "erro": raise Recusa("Buffer", 400, e.motivo) from None       # pedido recusado inteiro: nada foi criado
            raise
        if "post" not in r: raise Recusa("Buffer", 422, f"{r.get('message') or r.get('__typename')}")
        return r["post"]["id"]

    def ler(self, id_):
        return self._q("query($i: PostInput!) { post(input: $i) { status externalLink error { message } } }", {"id": id_})["post"]

    def tirar(self, id_):
        """Usado só pelo Parar tudo: o post programado sai do Buffer; o vídeo continua no Drive."""
        r = self._q("mutation($i: DeletePostInput!) { deletePost(input: $i) { __typename ... on MutationError { message } } }", {"id": id_}, repetir=False)["deletePost"]
        if r.get("__typename") != "DeletePostSuccess": raise Recusa("Buffer", 422, r.get("message") or "não tirou o post")
