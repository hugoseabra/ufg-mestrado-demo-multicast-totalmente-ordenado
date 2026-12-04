# X3B — Mesma rede, FIFO ligado

| Campo | Conteúdo |
| --- | --- |
| Objetivo | Mostrar o FIFO corrigindo a ultrapassagem: o ACK de or-a fica retido em va-a até m5 chegar. |
| Mecanismo comprovado | RF-03 |
| Topologia e injeção | Igual ao X3a, com FIFO do middleware ligado |
| Modos | ordem total |
| Resultado esperado | Os seis invariantes valem; o painel mostra pacote retido. |
| Resultado medido (AWS) | Todos entregam (1,5) e depois (12,1), 1111,00 nas 8; 1 pacote retido pelo FIFO. [../resultados/x3b/20261204-132126-tom](../resultados/x3b/20261204-132126-tom/summary.txt) |
| Livro | Distributed Systems, 4ª ed., §5.2, p. 263; §8.4, p. 525 |

Rodar: `make demo SCENARIO=x3b` (AWS) ou `make demo-sim SCENARIO=x3b` (simulador). Definição: [`scenarios/x3b.yaml`](../../scenarios/x3b.yaml).
