"""Blogger: post do dia, com data marcada."""
from rede import chamar, Recusa

G = "https://www.googleapis.com"


class Blogger:
    def __init__(self, acesso, endereco, base=G):
        self.h, self.b = {"Authorization": f"Bearer {acesso}"}, base
        self.id = chamar("Blogger", "GET", f"{base}/blogger/v3/blogs/byurl", headers=self.h, params={"url": endereco}).json()["id"]

    def _p(self, met, cam, **kw): return chamar("Blogger", met, f"{self.b}/blogger/v3/blogs/{self.id}/posts{cam}", headers=self.h, **kw).json()

    def rascunho(self, titulo, html, marcadores):
        return self._p("POST", "", params={"isDraft": "true"}, json={"kind": "blogger#post", "title": titulo, "content": html, "labels": marcadores})["id"]

    def programar(self, id_, quando): return self._p("POST", f"/{id_}/publish", params={"publishDate": quando}, repetir=True)

    def segurar(self, id_):
        s = self._p("GET", f"/{id_}", params={"view": "ADMIN"}).get("status")
        if s == "LIVE": return "publicado"
        if s != "DRAFT": self._p("POST", f"/{id_}/revert", repetir=True)
        return "segurado"
