# testoNews

Notícias do esporte em áudio, com voz natural, todo dia. O app (PWA) avisa no celular quando o episódio sai; ao tocar na notificação, ele abre e começa a tocar. Dá para pausar, mudar a velocidade e ouvir os últimos 30 dias.

Publicado em: https://aldenorneto.github.io/testo-news/

## Como funciona

1. Todo dia às 07:00 (Brasília) o GitHub Actions roda `gerar.py`: lê os feeds de esporte (ge, ESPN, Gazeta Esportiva), tira o que repete e o que é serviço ("onde assistir", palpites), monta o texto e converte em voz neural pt-BR (`edge-tts`, sem chave e sem custo).
2. O mp3 vai para `episodios/AAAA-MM-DD.mp3` e a lista para `episodios.json`; o GitHub Pages publica.
3. `enviar_push.py` manda o aviso (Web Push) aos aparelhos inscritos, guardados no Supabase (`inscricoes_push`).
4. O app abre com a cópia local, guarda a posição de cada episódio e mostra a tela de controles na tela de bloqueio.

O login é pelo GitHub (mesmo projeto Supabase do app Tarefas). O conteúdo dos áudios é público (são manchetes); o login serve para a inscrição das notificações, que só a conta `AldenorNeto` consegue gravar.

## Configuração única (o que só o dono faz)

1. **Supabase, SQL Editor:** rodar `schema.sql`.
2. **Supabase, Authentication > URL Configuration > Redirect URLs:** acrescentar `https://aldenorneto.github.io/testo-news/`.
3. **GitHub, Settings > Pages:** Source = branch `main`, pasta `/ (root)`.
4. **GitHub, Settings > Secrets and variables > Actions:**
   - `SUPABASE_SERVICE_KEY`: chave `service_role` do Supabase (Project Settings > API). Só o Actions lê; nunca vai para o código.
   - `VAPID_PRIVADA`: já cadastrada na criação do repo (a pública fica em `index.html`).
5. No celular (Chrome), abrir o endereço, entrar com o GitHub, "Instalar app", e em Ajustes tocar em "Ativar notificações".

## Rodar na mão

```
pip install -r requirements.txt
python gerar.py            # gera o episódio de hoje
python -m pytest testes    # testes do gerador
```

Para repetir a geração e o aviso: Actions > "Episódio do dia" > Run workflow (marque "avisar" para reenviar a notificação).

## Ajustes

- Voz e velocidade: `VOZ` e `VELOCIDADE` em `gerar.py` (`python -m edge_tts --list-voices` lista as vozes pt-BR).
- Fontes: lista `FEEDS` em `gerar.py`. Quantidade de manchetes: `--max`.
- Horário: `cron` em `.github/workflows/diario.yml` (está em UTC; 10:00 UTC = 07:00 em Brasília).

## Limites

- `edge-tts` usa o serviço de voz do Microsoft Edge sem contrato oficial; se um dia sair do ar, troque a função `falar` por outra voz (Google Cloud TTS, por exemplo).
- Cada episódio tem cerca de 0,7 MB; o histórico do git cresce uns 250 MB por ano.
- O Android pode barrar o início automático do áudio ao abrir pela notificação; nesse caso o app destaca o player e um toque em play resolve.
