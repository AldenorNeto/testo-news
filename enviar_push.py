"""Avisa os aparelhos inscritos de que o episódio do dia saiu (Web Push).

Variáveis de ambiente: SUPABASE_URL, SUPABASE_SERVICE_KEY (lê as inscrições), VAPID_PRIVADA.
Inscrição vencida (404/410) é apagada. Falha de um aparelho não impede os outros.
"""
import json
import os
import sys
from pathlib import Path

import requests
from pywebpush import WebPushException, webpush

RAIZ = Path(__file__).parent
CONTATO = "mailto:testonews@users.noreply.github.com"  # exigido pela biblioteca; endereço genérico, não é e-mail pessoal


def principal():
    url, chave, vapid = (os.environ.get(k) for k in ("SUPABASE_URL", "SUPABASE_SERVICE_KEY", "VAPID_PRIVADA"))
    if not (url and chave and vapid):
        print("aviso: faltam segredos (SUPABASE_URL, SUPABASE_SERVICE_KEY, VAPID_PRIVADA): sem notificação")
        return
    episodio = json.loads((RAIZ / "episodios.json").read_text("utf-8"))[0]
    carga = json.dumps({
        "titulo": "testoNews: o áudio de hoje saiu",
        "corpo": episodio["titulo"],
        "tocar": episodio["data"],
    }, ensure_ascii=False)

    cab = {"apikey": chave, "Authorization": f"Bearer {chave}"}
    r = requests.get(f"{url}/rest/v1/inscricoes_push?select=id,endpoint,chaves", headers=cab, timeout=30)
    r.raise_for_status()
    enviados = 0
    for ins in r.json():
        try:
            webpush({"endpoint": ins["endpoint"], "keys": ins["chaves"]}, carga,
                    vapid_private_key=vapid, vapid_claims={"sub": CONTATO}, ttl=6 * 3600)
            enviados += 1
        except WebPushException as erro:
            status = getattr(erro.response, "status_code", None)
            if status in (404, 410):
                requests.delete(f"{url}/rest/v1/inscricoes_push?id=eq.{ins['id']}", headers=cab, timeout=30)
                print(f"inscrição vencida removida ({ins['id']})")
            else:
                print(f"falha ao avisar {ins['id']}: {erro}", file=sys.stderr)
    print(f"avisos enviados: {enviados}")


if __name__ == "__main__":
    principal()
