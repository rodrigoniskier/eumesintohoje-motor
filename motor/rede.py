"""Chamadas HTTP com nova tentativa só onde repetir não duplica nada. Erros saem sem endereço nem acesso."""
import time
import requests


class Recusa(RuntimeError):
    def __init__(self, servico, status, motivo):
        super().__init__(f"{servico} respondeu {status}: {motivo}"); self.status, self.motivo = status, motivo


def _motivo(r):
    try:
        e = r.json().get("error", {})
        if isinstance(e, str): return e
        m = e.get("error_user_msg") or e.get("message") or ""
        rs = [x.get("reason", "") for x in e.get("errors", [])] if isinstance(e.get("errors"), list) else []
        return (m + (" (" + ", ".join(rs) + ")" if any(rs) else ""))[:300] or "sem detalhe"
    except ValueError:
        return "sem detalhe"


def chamar(servico, metodo, url, repetir=None, ok=(200, 201, 204), tempo=60, **kw):
    """repetir=None: repete em GET e só. repetir=True: quem chama garante que repetir não duplica."""
    vezes = 5 if (repetir if repetir is not None else metodo == "GET") else 1
    for n in range(vezes):
        try:
            r = requests.request(metodo, url, timeout=tempo, **kw)
        except requests.RequestException as e:
            if n == vezes - 1: raise Recusa(servico, "nada", type(e).__name__) from None
            time.sleep(2 ** n * 2); continue
        if r.status_code in ok: return r
        if n < vezes - 1 and (r.status_code in (429, 500, 502, 503, 504)): time.sleep(2 ** n * 2); continue
        raise Recusa(servico, r.status_code, _motivo(r))
