# `core` — middleware (camada do meio da Fig. 5.8)

Aqui mora o protocolo inteiro. É código puro e síncrono, sem rede, sem relógio de parede e sem threads: entra um pedido de multicast ou um pacote recebido, saem os pacotes a enviar, as mensagens a entregar e os eventos observados (`Output`). Por isso o mesmo código roda no simulador dos testes e nas instâncias EC2. Só usa a biblioteca padrão.

| Arquivo | O que faz | Livro |
| --- | --- | --- |
| `clock.py` | Relógio de Lamport: `C ← C+1` ao enviar, `C ← max(C, ts)+1` ao receber | §5.2.1, p. 262 |
| `packet.py` | Pacote (`MSG`, `ACK`, `ENTER`, `RELEASE`); a chave de uma mensagem é `(ts, sender)` | §5.2, p. 262 (desempate por id) |
| `fifo.py` | Ordem FIFO por emissor: numera a saída e retém o que chega adiantado; descarta duplicados | premissa da p. 264; §8.4, p. 525 |
| `holdback.py` | Fila de retenção ordenada por `(ts, id)` e conjunto de ACKs por mensagem (ACK pode chegar antes da mensagem) | §5.2, p. 262 (desempate por id) |
| `middleware.py` | Orquestra tudo: modo `naive` (entrega ao receber) e `tom` (fila + ACK + regra de entrega); opção de ACK implícito | §5.2, p. 262–264; exercício da p. 264 |
| `events.py` | Eventos `SEND`, `RECV`, `FIFO_HELD`, `QUEUED`, `DELIVERED`, `DROPPED`, `CS_ENTER`, `CS_EXIT` e o tipo `Output` | PRD RF-10 |

Regra de entrega (`tom`): a cabeça da fila sai quando todos os outros processos a reconheceram, e o laço repete enquanto a nova cabeça também puder sair. A entrega não avança o relógio.

Relógio: o livro (p. 262) conta como evento enviar, entregar à aplicação ou qualquer evento interno. Aqui o relógio avança ao enviar e ao receber da rede, e a entrega que sai da fila **não** avança: é a leitura que reproduz os valores do slide 14 da disciplina (decisão do PRD, §4).
