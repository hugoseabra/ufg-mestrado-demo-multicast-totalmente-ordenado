# `node` — processo de uma réplica (EC2)

Um nó = uma máquina. O processo junta as três camadas (aplicação, middleware, rede) e expõe uma API HTTP de controle numa porta separada da do protocolo. O runner e o painel usam essa API, mas não participam do protocolo: se caírem, os nós continuam.

| Arquivo | O que faz |
| --- | --- |
| `config.py` | Lê `/etc/tom/node.yaml`: id, região, zona, portas, lista de pares (`peers`), modo, FIFO, ACK implícito, relógio inicial, aplicação e modelador de enlace |
| `server.py` | Laço asyncio com o transporte TCP e a API FastAPI |

API de controle (porta 7100):

| Rota | Para quê |
| --- | --- |
| `POST /schedule` | Agenda uma operação para uma hora de parede exata; recusa com 409 se a hora já passou |
| `GET /state` | Relógio, fila, ordem de chegada, log, hash, saldo, pacotes |
| `GET /events?since=n` | Eventos a partir do n-ésimo |
| `POST /reset` | Zera o estado e troca modo, FIFO, relógio inicial e injeção |
| `GET /health` | Verificação de vida |

Rodar: `python -m tom.node.server --config /etc/tom/node.yaml` (na AWS, dentro de um contêiner Docker com `--network host`).
