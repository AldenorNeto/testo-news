"""Gera o episódio do dia do testoNews: lê feeds de esporte, monta o texto e converte em voz natural.

Saída: episodios/AAAA-MM-DD.mp3 e episodios.json (lista dos últimos dias, do mais novo ao mais antigo).
Uso: python gerar.py [--hoje AAAA-MM-DD] [--max 12]
"""
import argparse
import asyncio
import difflib
import html
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import edge_tts
import feedparser
import requests
from mutagen.mp3 import MP3

RAIZ = Path(__file__).parent
PASTA = RAIZ / "episodios"
INDICE = RAIZ / "episodios.json"
FUSO = timezone(timedelta(hours=-3))  # Brasília (sem horário de verão)
VOZ = "pt-BR-AntonioNeural"
VELOCIDADE = "+8%"
GUARDAR_DIAS = 30
JANELA_HORAS = 26

FEEDS = [
    ("ge", "https://ge.globo.com/rss/ge/"),
    ("ESPN", "https://www.espn.com.br/espn/rss/news"),
    ("Gazeta Esportiva", "https://www.gazetaesportiva.com/feed/"),
]


def limpar(texto):
    texto = re.sub(r"<[^>]+>", " ", texto or "")
    texto = html.unescape(texto)
    return re.sub(r"\s+", " ", texto).strip()


# Serviço e agenda (onde assistir, palpites...) não é notícia para ouvir.
SERVICO = re.compile(r"\b(o que assistir|onde assistir|como assistir|onde vai passar|palpites?|escalaç(ão|ões)|prováveis|agenda d[eo]|horários? e onde|veja a programação|quiz|enquete)\b", re.I)


def normal(titulo):
    return re.sub(r"[^a-z0-9 ]", "", titulo.lower())


def data_da_entrada(e):
    bruto = e.get("published") or e.get("updated")
    if not bruto:
        return None
    try:
        d = parsedate_to_datetime(bruto)
    except (TypeError, ValueError):
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def coletar(agora, janela_horas=JANELA_HORAS):
    """Manchetes recentes de todos os feeds. Feed fora do ar não derruba o resto."""
    itens = []
    for fonte, url in FEEDS:
        try:
            r = requests.get(url, headers={"User-Agent": "Mozilla/5.0 testoNews"}, timeout=25)
            r.raise_for_status()
        except Exception as erro:
            print(f"aviso: {fonte} falhou ({erro})", file=sys.stderr)
            continue
        for e in feedparser.parse(r.content).entries:
            d = data_da_entrada(e)
            if not d or agora - d > timedelta(hours=janela_horas):
                continue
            titulo = limpar(e.get("title"))
            if len(titulo) < 15 or SERVICO.search(titulo):
                continue
            itens.append({"fonte": fonte, "titulo": titulo, "resumo": limpar(e.get("summary")), "data": d})
    return itens


def sem_repetidas(itens):
    """Tira a mesma notícia dada por veículos diferentes (títulos parecidos); fica a mais recente."""
    itens = sorted(itens, key=lambda i: i["data"], reverse=True)
    mantidas = []
    for i in itens:
        if any(difflib.SequenceMatcher(None, normal(i["titulo"]), normal(m["titulo"])).ratio() > 0.62 for m in mantidas):
            continue
        mantidas.append(i)
    return mantidas


def frase_do_resumo(item):
    """Uma frase de contexto, só se o resumo trouxer algo além do título."""
    resumo = item["resumo"]
    if len(resumo) < 40 or normal(resumo).startswith(normal(item["titulo"])[:40]):
        return ""
    corte = re.split(r"(?<=[.!?])\s", resumo)[0]
    return corte if 30 <= len(corte) <= 220 else ""


def montar_texto(itens, dia):
    dia_extenso = f"{dia.day} de {['janeiro','fevereiro','março','abril','maio','junho','julho','agosto','setembro','outubro','novembro','dezembro'][dia.month-1]}"
    partes = [f"Bom dia. Estas são as notícias do esporte de hoje, {dia_extenso}."]
    for n, i in enumerate(itens, 1):
        titulo = i["titulo"].rstrip(".")
        extra = frase_do_resumo(i)
        partes.append(f"{titulo}. {extra}".strip())
    partes.append("E essas foram as notícias. Bom dia e bom treino.")
    return "\n\n".join(partes)


def titulo_do_episodio(itens):
    """Duas primeiras manchetes viram o título do dia."""
    curtos = [re.split(r"[:,]", i["titulo"])[0].strip() for i in itens[:2]]
    return " e ".join(curtos) if curtos else "Notícias do esporte"


async def falar(texto, destino):
    await edge_tts.Communicate(texto, VOZ, rate=VELOCIDADE).save(str(destino))


def atualizar_indice(novo):
    atual = json.loads(INDICE.read_text("utf-8")) if INDICE.exists() else []
    era_novo = all(e["data"] != novo["data"] for e in atual)
    atual = [e for e in atual if e["data"] != novo["data"]] + [novo]
    atual.sort(key=lambda e: e["data"], reverse=True)
    limite = (datetime.fromisoformat(novo["data"]) - timedelta(days=GUARDAR_DIAS)).date().isoformat()
    for velho in [e for e in atual if e["data"] < limite]:
        (PASTA / velho["arquivo"]).unlink(missing_ok=True)
    atual = [e for e in atual if e["data"] >= limite]
    INDICE.write_text(json.dumps(atual, ensure_ascii=False, indent=1), "utf-8")
    return era_novo


def principal():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hoje", help="AAAA-MM-DD (padrão: hoje em Brasília)")
    ap.add_argument("--max", type=int, default=12)
    args = ap.parse_args()

    agora = datetime.now(FUSO)
    dia = datetime.fromisoformat(args.hoje) if args.hoje else agora
    itens = sem_repetidas(coletar(agora))[: args.max]
    if len(itens) < 3:
        sys.exit(f"só {len(itens)} notícia(s) recente(s): não gero episódio para não publicar um quase vazio")

    texto = montar_texto(itens, dia)
    arquivo = f"{dia.date().isoformat()}.mp3"
    PASTA.mkdir(exist_ok=True)
    asyncio.run(falar(texto, PASTA / arquivo))
    duracao = round(MP3(PASTA / arquivo).info.length)
    if duracao < 30:
        (PASTA / arquivo).unlink(missing_ok=True)
        sys.exit("áudio gerado ficou curto demais: descartado")

    era_novo = atualizar_indice({
        "data": dia.date().isoformat(),
        "titulo": titulo_do_episodio(itens),
        "arquivo": arquivo,
        "duracao": duracao,
        "manchetes": [{"titulo": i["titulo"], "fonte": i["fonte"]} for i in itens],
    })
    print(f"ok: {arquivo}, {duracao}s, {len(itens)} manchetes")
    saida = os.environ.get("GITHUB_OUTPUT")
    if saida:  # o workflow só avisa no celular quando o episódio do dia é novo
        with open(saida, "a", encoding="utf-8") as f:
            f.write(f"novo={'true' if era_novo else 'false'}\n")


if __name__ == "__main__":
    principal()
