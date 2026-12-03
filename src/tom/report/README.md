# `report` — relatório de cada execução

Cada `make demo` grava uma pasta `docs/resultados/<cenário>/<data-hora>-<modo>/` com:

| Arquivo | Conteúdo |
| --- | --- |
| `events.jsonl` | Todos os eventos de todas as réplicas, em ordem de relógio de parede |
| `summary.txt` | Convergência, latência de entrega (p50/p99), pacotes por multicast, fila máxima, retidos FIFO, saldo e hash por réplica, e o veredito dos invariantes |
| `result.json` | Ordem de chegada, log, saldo e hash por réplica, em formato de máquina |
| `spacetime.png` | Diagrama espaço-tempo no estilo do slide 14: uma linha por réplica, seta de cada envio a cada recebimento, relógio de Lamport anotado em cada evento |

Regra de desenho (PRD §9): o recebimento nunca aparece antes do envio. Entre máquinas, o erro de sincronia de relógio pode ser da ordem da latência intra-regional (1 ms); quando isso acontece, o recebimento é desenhado logo depois do envio.

Os números e as imagens dos slides vêm daqui, de execuções reais na AWS.
