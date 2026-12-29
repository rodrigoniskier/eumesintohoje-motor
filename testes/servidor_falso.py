"""Imita Drive, YouTube, Blogger, Instagram e GitHub na própria máquina, com falhas de propósito, para testar o motor sem tocar em conta nenhuma."""
import base64, datetime as dt, hashlib, json, re, threading, urllib.parse as up
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PASTA = "application/vnd.google-apps.folder"


class Mundo:
    def __init__(self): self.arq, self.videos, self.posts, self.midias, self.recip, self.rel, self.sess = {}, {}, {}, {}, {}, {}, {}; self.pedidos = []; self.gh, self.ramos = {}, []; self.n = 0; self.falhas = []; self.log = []; self.canal, self.perfil = "@eumesintohoje", "eumesintohoje"; self.tt, self.tt_nome, self.tt_solto, self.tt_cheio, self.subidos = {}, "eumesintohoje", False, False, {}
    def novo(self, p="x"): self.n += 1; return f"{p}{self.n}"
    def pasta(self, pai, nome): i = self.novo("p"); self.arq[i] = self._m(i, nome, PASTA, pai); return i
    def _m(self, i, nome, tipo, pai):
        t = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(milliseconds=self.n)).isoformat(); return {"id": i, "name": nome, "mimeType": tipo, "parents": [pai], "createdTime": t, "modifiedTime": t, "trashed": False}
    def por(self, pai, nome, dados, tipo="application/octet-stream", id_=None):
        i = id_ or self.novo("f")
        if not id_: self.arq[i] = self._m(i, nome, tipo, pai)
        self.n += 1; self.arq[i].update(dados=dados, md5Checksum=hashlib.md5(dados).hexdigest(), size=str(len(dados)), modifiedTime=(dt.datetime.now(dt.timezone.utc) + dt.timedelta(milliseconds=self.n)).isoformat()); return i
    def filhos(self, pai): return [{k: v for k, v in a.items() if k != "dados"} for a in self.arq.values() if pai in a["parents"] and not a["trashed"]]
    def ler(self, pai, nome): return next((a["dados"] for a in self.arq.values() if a["name"] == nome and pai in a["parents"] and not a["trashed"]), None)


def servidor(m):
    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        def log_message(self, *a): pass
        def sai(self, st, obj=None, h=None):
            b = b"" if obj is None else obj if isinstance(obj, bytes) else json.dumps(obj).encode()
            self.send_response(st)
            for k, v in (h or {}).items(): self.send_header(k, v)
            self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
        def corpo(self): return self.rfile.read(int(self.headers.get("Content-Length") or 0))
        def trata(self):
            u = up.urlparse(self.path); q = {k: v[0] for k, v in up.parse_qs(u.query).items()}; c = u.path; me = self.command; b = self.corpo(); base = f"http://{self.headers['Host']}"
            m.log.append((me, c, q))
            for f in list(m.falhas):          # (método, pedaço do caminho, "antes"|"depois", status ou None para cortar a ligação)
                if f[0] == me and f[1] in c and f[2] == "antes": m.falhas.remove(f); return self.connection.close() if f[3] is None else self.sai(f[3], {"error": {"message": "falha de teste"}})
            r = self.rota(me, c, q, b, base)
            for f in list(m.falhas):
                if f[0] == me and f[1] in c and f[2] == "depois": m.falhas.remove(f); self.close_connection = True; return self.connection.close()
            self.sai(*r)
        do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = trata
        def rota(self, me, c, q, b, base):
            J = lambda: json.loads(b or b"{}")
            # Drive
            if c == "/drive/v3/files" and me == "GET":
                p = re.match(r"'([^']+)' in parents", q["q"]).group(1); return 200, {"files": m.filhos(p)}
            if c == "/drive/v3/files": j = J(); return 200, {"id": m.pasta(j["parents"][0], j["name"])}
            if x := re.fullmatch(r"/drive/v3/files/(\w+)/copy", c): j = J(); i = m.por(j["parents"][0], j["name"], m.arq[x[1]]["dados"]); return 200, {"id": i, "md5Checksum": m.arq[i]["md5Checksum"]}
            if x := re.fullmatch(r"/drive/v3/files/(\w+)", c):
                a = m.arq[x[1]]
                if me == "PATCH": a["trashed"] = J().get("trashed", a["trashed"]); return 200, {}
                return 200, a["dados"]
            if c == "/upload/drive/v3/files" and q.get("uploadType") == "multipart":
                k = self.headers["Content-Type"].split("boundary=")[1].encode(); ps = [x.split(b"\r\n\r\n", 1)[1].rsplit(b"\r\n", 1)[0] for x in b.split(b"--" + k)[1:-1]]; j = json.loads(ps[0]); return 200, {"id": m.por(j["parents"][0], j["name"], ps[1], j["mimeType"])}
            if c.startswith("/upload/drive/v3/files") and q.get("uploadType") == "media": i = c.rsplit("/", 1)[1]; m.por(None, None, b, id_=i); return 200, {"id": i}
            if c.startswith("/upload/drive/v3/files"):
                s = m.novo("s"); m.sess[s] = ("drive", c.rsplit("/", 1)[1] if me == "PATCH" else None, J()); return 200, {}, {"Location": f"{base}/sessao/{s}"}
            if c.startswith("/sessao/"):
                s = m.sess[c.split("/")[2]]
                if s[0] == "drive": i = m.por((s[2].get("parents") or [None])[0], s[2]["name"], b, self.headers["Content-Type"], s[1]); return 200, {k: v for k, v in m.arq[i].items() if k != "dados"}
                r = self.headers["Content-Range"]; tam = int(r.split("/")[1])
                if not r.startswith("bytes */"): s[3].extend(b)
                if len(s[3]) < tam: return 308, None, ({"Range": f"bytes=0-{len(s[3]) - 1}"} if s[3] else {})
                if not s[4]: i = m.novo("yt"); s[4].append(i); m.videos[i] = {"id": i, **s[2], "tam": len(s[3])}
                return 200, {"id": s[4][0]}
            # YouTube
            if c == "/youtube/v3/channels": return 200, {"items": [{"snippet": {"customUrl": m.canal}}]}
            if c == "/upload/youtube/v3/videos": s = m.novo("s"); m.sess[s] = ("yt", None, J(), bytearray(), []); return 200, {}, {"Location": f"{base}/sessao/{s}"}
            if c == "/upload/youtube/v3/thumbnails/set": m.videos[q["videoId"]]["capa"] = len(b); return 200, {}
            if c == "/youtube/v3/videos":
                if me == "PUT": j = J(); m.videos[j["id"]]["status"] = j["status"]; return 200, {}
                v = m.videos.get(q["id"]); s = dict(v["status"]) if v else {}
                if s.get("publishAt"): s["publishAt"] = dt.datetime.fromisoformat(s["publishAt"]).astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                return 200, {"items": [{**v, "status": s}] if v else []}
            # Blogger
            if c == "/blogger/v3/blogs/byurl": return 200, {"id": "b1"}
            if c == "/blogger/v3/blogs/b1/posts": i = m.novo("9"); m.posts[i] = {"id": i, "status": "DRAFT", **J()}; return 200, m.posts[i]
            if x := re.fullmatch(r"/blogger/v3/blogs/b1/posts/(\w+)(/\w+)?", c):
                p = m.posts[x[1]]
                if x[2] == "/publish": p.update(status="SCHEDULED", published=q["publishDate"], url="http://eumesintohoje.blogspot.com/x.html")
                if x[2] == "/revert": p["status"] = "DRAFT"
                return 200, p
            # Instagram
            if c == "/ig/me/assigned_instagram_accounts": return 200, {"data": [{"id": "88", "username": "outra_conta"}, {"id": "77", "username": m.perfil}]}
            if c == "/ig/77/media" and self.command == "GET": return 200, {"data": [{"id": k, "caption": v.get("caption"), "permalink": f"https://insta.example/{k}"} for k, v in m.midias.items()]}
            if c == "/ig/77/media": i = m.novo("5"); f = dict(up.parse_qsl(b.decode())); m.recip[i] = {"status": "FINISHED", **f}; return 200, {"id": i}
            if c == "/ig/77/media_publish": r = dict(up.parse_qsl(b.decode()))["creation_id"]; m.recip[r]["status"] = "PUBLISHED"; i = m.novo("6"); m.midias[i] = m.recip[r]; return 200, {"id": i}
            if x := re.fullmatch(r"/ig/(\w+)", c): return 200, {"status_code": m.recip[x[1]]["status"]} if x[1] in m.recip else {"permalink": "https://www.instagram.com/reel/x/"}
            # Buffer (TikTok)
            if c == "/tt/uploads":
                if self.headers["Tus-Resumable"] != "1.0.0" or int(self.headers["Upload-Length"]) != len(b): return 400, {"message": "envio torto"}
                i = m.novo("as"); m.subidos[i] = "processing"; return 201, {"id": i, "type": "video", "status": "processing"}
            if c == "/tt":
                if self.headers["Authorization"] != "Bearer acesso-tiktok": return 401, {"message": "Unauthorized"}
                j = J(); g = j["query"]; i = (j.get("variables") or {}).get("i", {})
                if "organizations" in g: return 200, {"data": {"account": {"organizations": [{"id": "o1"}]}}}
                if "channels(" in g: return 200, {"data": {"channels": [{"id": "c0", "name": "outra", "service": "tiktok", "isDisconnected": False, "isLocked": False}, {"id": "c9", "name": m.tt_nome, "service": "instagram", "isDisconnected": False, "isLocked": False}, {"id": "c1", "name": m.tt_nome, "service": "tiktok", "isDisconnected": m.tt_solto, "isLocked": False}]}}
                if "assets(" in g: k = i["ids"][0]; m.subidos[k] = "ready"; return 200, {"data": {"assets": {"edges": [{"node": {"id": k, "status": "ready"}}]}}}
                if "createPost" in g:
                    if m.tt_cheio: return 200, {"data": {"createPost": {"__typename": "LimitReachedError", "message": "limite de 10 programados"}}}
                    assert m.subidos[i["assets"][0]["video"]["id"]] == "ready"; k = m.novo("tk"); m.tt[k] = {"id": k, "status": "draft" if i["saveToDraft"] else "scheduled", **i}
                    return 200, {"data": {"createPost": {"__typename": "PostActionSuccess", "post": {"id": k, "status": m.tt[k]["status"], "dueAt": i["dueAt"]}}}}
                if "deletePost" in g: m.tt.pop(i["id"]); return 200, {"data": {"deletePost": {"__typename": "DeletePostSuccess"}}}
                if "post(" in g: x = m.tt[i["id"]]; return 200, {"data": {"post": {"status": x["status"], "externalLink": "https://www.tiktok.com/@eumesintohoje/video/1" if x["status"] == "sent" else None, "error": {"message": "conta desligada"} if x["status"] == "error" else None}}}
            # GitHub
            if c.endswith("/releases") and me == "POST": i = m.novo("7"); m.rel[i] = J(); return 201, {"id": i}
            if x := re.search(r"/releases/(\w+)/assets$", c): m.rel[x[1]]["dados"] = b; return 201, {"id": x[1]}
            if x := re.search(r"/releases/assets/(\w+)$", c): return 302, None, {"Location": "https://assinado.example/short.mp4?sig=x"}
            if x := re.search(r"/releases/(\w+)$", c): m.rel.pop(x[1], None); return 204, None
            # o que só o painel usa
            if c == "/token": return 200, {"access_token": "acesso-novo", "refresh_token": "permanente"}
            if c == "/ig/v26.0/me/assigned_instagram_accounts": return 200, {"data": [{"id": "88", "username": "outra_conta"}, {"id": "77", "username": m.perfil}]}
            if c.endswith("/dispatches"): m.pedidos.append({"fluxo": c.split("/")[-2], **J()["inputs"]}); return 204, None
            if "/actions/workflows/" in c: return 200, {"id": 1}
            if c == "/drive/v3/about": return 200, {"user": {"emailAddress": "dono@exemplo.com"}}
            if x := re.fullmatch(r"/repos/[^/]+/[^/]+/contents/(.+)", c):
                k = x[1]
                if me == "PUT": j = J(); m.gh[k] = base64.b64decode(j["content"]); m.ramos.append(j["branch"]); return 201, {}
                if k in m.gh: return 200, {"name": k.rsplit("/", 1)[-1], "content": base64.encodebytes(m.gh[k]).decode()}
                return 200, [{"name": f[len(k) + 1:]} for f in m.gh if f.startswith(k + "/")]
            if re.fullmatch(r"/repos/[^/]+/[^/]+", c): return 200, {"permissions": {"push": True}}
            # comandos do teste
            if c == "/_gh": j = J(); m.gh.update({k: v.encode() for k, v in j.items()}); return 200, {"arquivos": {k: v.decode("utf-8", "replace") for k, v in m.gh.items()}, "ramos": m.ramos}
            if c == "/_por": j = J(); i = m.pasta(j["pai"], j["nome"]) if j.get("pasta") else m.por(j["pai"], j["nome"], j["dados"].encode()); return 200, {"id": i}
            if c == "/_pasta": return 200, {"arquivos": {a["name"]: {"id": a["id"], "md5": a.get("md5Checksum"), "texto": a["dados"].decode("utf-8", "replace") if "dados" in a and len(a["dados"]) < 9000 else ""} for a in m.arq.values() if q["id"] in a["parents"] and not a["trashed"]}}
            if c == "/_mundo": p, m.pedidos = m.pedidos, []; return 200, {"pedidos": p, "videos": list(m.videos.values()), "posts": list(m.posts.values()), "midias": list(m.midias.values()), "tiktok": list(m.tt.values())}
            if c == "/_publicar_tudo":
                for v in m.videos.values(): v["status"]["privacyStatus"] = "public" if v["status"].get("publishAt") else "private"
                for x in m.posts.values(): x["status"] = "LIVE" if x["status"] == "SCHEDULED" else x["status"]
                for x in m.tt.values(): x["status"] = "sent" if x["status"] == "scheduled" else x["status"]
                return 200, {}
            return 404, {"error": {"message": "rota " + c}}
    s = ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=s.serve_forever, daemon=True).start(); return s, f"http://127.0.0.1:{s.server_port}"


if __name__ == "__main__":
    import time
    print(servidor(Mundo())[1], flush=True)
    while True: time.sleep(60)
