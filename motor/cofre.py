"""Pedido lacrado entre o painel (Apps Script) e o GitHub.

O painel manda, em cada pedido, acessos que valem cerca de uma hora. Como este repositório é público, eles viajam cifrados:
fluxo HMAC-SHA256 em modo contador, com autenticação (cifra e depois autentica). A chave de 32 bytes fica no segredo
MOTOR_CHAVE do GitHub e nas propriedades do painel. O mesmo código existe em JavaScript no painel."""
import base64, hashlib, hmac, json, os, secrets, sys, time

VALIDADE = 45 * 60


def _h(k, m): return hmac.new(k, m, hashlib.sha256).digest()


def _fluxo(k, nonce, n):
    return b"".join(_h(k, nonce + i.to_bytes(4, "big")) for i in range((n + 31) // 32))[:n]


def lacrar(obj, chave):
    k = base64.b64decode(chave); nonce = secrets.token_bytes(16)
    m = json.dumps(obj, ensure_ascii=False).encode()
    c = bytes(a ^ b for a, b in zip(m, _fluxo(_h(k, b"cifra"), nonce, len(m))))
    return base64.b64encode(nonce + c + _h(_h(k, b"selo"), nonce + c)).decode()


def abrir(texto, chave, agora=None):
    k = base64.b64decode(chave)
    if len(k) != 32: raise ValueError("a chave do motor precisa ter 32 bytes")
    b = base64.b64decode(texto); nonce, c, selo = b[:16], b[16:-32], b[-32:]
    if not hmac.compare_digest(selo, _h(_h(k, b"selo"), nonce + c)): raise ValueError("o pedido não foi lacrado com a chave deste motor")
    obj = json.loads(bytes(a ^ b for a, b in zip(c, _fluxo(_h(k, b"cifra"), nonce, len(c)))).decode())
    idade = (agora or time.time()) - obj["feito_em"]
    if not -300 < idade < VALIDADE: raise ValueError("o pedido venceu; peça de novo pelo painel")
    return obj


def segredos(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == "acessos": yield from (x for x in _folhas(v))
            else: yield from segredos(v)


def _folhas(o):
    if isinstance(o, dict):
        for v in o.values(): yield from _folhas(v)
    elif isinstance(o, str) and len(o) > 5: yield o


def pedido(acao):
    """Lê o pedido do ambiente, esconde os acessos no registro público e confere se é para esta ação."""
    p = abrir(os.environ["PEDIDO"], os.environ["MOTOR_CHAVE"])
    if os.environ.get("GITHUB_ACTIONS"):
        for s in segredos(p): print(f"::add-mask::{s}")
        sys.stdout.flush()
    if p["acao"] != acao: raise ValueError("o pedido é para outra etapa")
    return p
