# `panel` — painel de terminal (Rich)

Mostra o estado das réplicas para a gravação do vídeo. Não participa do protocolo: só lê a API de controle dos nós (ao vivo) ou um arquivo de eventos gravado (reprodução).

Uma coluna por réplica (nome, região, relógio de Lamport) e, de cima para baixo:

| Linha | O que mostra |
| --- | --- |
| chegada | ordem em que as mensagens de aplicação chegaram da rede (a entrada) |
| fila | fila de retenção, com os ACKs que ainda faltam para cada mensagem |
| retidos FIFO | pacotes que chegaram adiantados e esperam os anteriores do mesmo emissor |
| entrega | ordem em que as mensagens foram entregues à aplicação (a saída) |
| saldo | saldo da conta replicada |

No rodapé fica o veredito: "convergiram" ou "divergiram" (hash do log e saldo).

| Modo | Comando |
| --- | --- |
| Lado a lado (fim do cenário) | `python -m tom.runner.cli demo x1 --target aws --panel [--record]` |
| Ao vivo | `python -m tom.panel.dashboard live --inventory infra/ansible/inventory.yml [--record]` |
| Reprodução | `python -m tom.panel.dashboard replay docs/resultados/<id>/<execução>/events.jsonl` |

`--record` é o modo de gravação: colunas compactas, para os 8 nós caberem em tela cheia. Todos os textos visíveis ficam em `labels.py`.
