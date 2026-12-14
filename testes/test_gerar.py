import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import gerar  # noqa: E402

AGORA = datetime(2026, 12, 14, 10, 0, tzinfo=timezone.utc)


def item(titulo, resumo="", horas=1, fonte="ge"):
    return {"fonte": fonte, "titulo": titulo, "resumo": resumo, "data": AGORA - timedelta(hours=horas)}


def test_remove_mesma_noticia_de_veiculos_diferentes():
    itens = [
        item("Vini Jr marca golaço e Real Madrid atropela o Osasuna", horas=3, fonte="ESPN"),
        item("Vini Jr marca golaço, Real Madrid atropela Osasuna e segue perseguição", horas=1),
        item("Náutico anuncia três reforços para 2027", horas=2),
    ]
    r = gerar.sem_repetidas(itens)
    assert len(r) == 2
    assert r[0]["fonte"] == "ge"  # fica a mais recente


def test_servico_nao_vira_noticia():
    assert gerar.SERVICO.search("O que assistir nesta segunda-feira no Disney+")
    assert gerar.SERVICO.search("Palpites da rodada")
    assert not gerar.SERVICO.search("Flamengo define nova estrutura do futebol para 2027")


def test_frase_do_resumo_ignora_resumo_igual_ao_titulo():
    assert gerar.frase_do_resumo(item("Hugo é campeão do WTT Finals", "Hugo é campeão do WTT Finals em Hong Kong")) == ""
    r = gerar.frase_do_resumo(item("Hugo é campeão", "O brasileiro venceu a final por 3 sets a 1 e levou o título. Outra frase."))
    assert r.startswith("O brasileiro venceu")


def test_texto_e_titulo():
    itens = [item("Charles perde o cinturão BFM: luta foi decidida no quinto round"), item("Palmeiras tem sonho de mundial adiado")]
    texto = gerar.montar_texto(itens, datetime(2026, 12, 14))
    assert "14 de dezembro" in texto and "Palmeiras tem sonho de mundial adiado." in texto
    assert gerar.titulo_do_episodio(itens) == "Charles perde o cinturão BFM e Palmeiras tem sonho de mundial adiado"


def test_indice_guarda_30_dias_e_reconhece_dia_repetido(tmp_path, monkeypatch):
    monkeypatch.setattr(gerar, "PASTA", tmp_path)
    monkeypatch.setattr(gerar, "INDICE", tmp_path / "episodios.json")
    (tmp_path / "2026-10-01.mp3").write_bytes(b"x")
    gerar.INDICE.write_text(json.dumps([{"data": "2026-10-01", "arquivo": "2026-10-01.mp3"}]), "utf-8")
    novo = {"data": "2026-12-14", "arquivo": "2026-12-14.mp3", "titulo": "t", "duracao": 100, "manchetes": []}
    assert gerar.atualizar_indice(novo) is True
    assert [e["data"] for e in json.loads(gerar.INDICE.read_text("utf-8"))] == ["2026-12-14"]
    assert not (tmp_path / "2026-10-01.mp3").exists()
    assert gerar.atualizar_indice(novo) is False
