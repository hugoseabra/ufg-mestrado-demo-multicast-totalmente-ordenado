# X3A — ACK ultrapassa a mensagem; FIFO desligado

| Campo | Conteúdo |
| --- | --- |
| Objetivo | Mostrar que a ordem total depende de canais FIFO: sem o FIFO do middleware, o ACK de or-a para m1 passa na frente de m5 e va-a entrega fora de ordem. |
| Mecanismo comprovado | RF-03 (FIFO por emissor), controle negativo |
| Topologia e injeção | Inter; o primeiro pacote de or-a para va-a atrasa 300 ms (injeção determinística); va-a começa com relógio 5 |
| Modos | ordem total |
| Resultado esperado | A ordem total quebra. |
| Resultado medido (AWS) | va-a entregou (12,1) antes de (1,5) e ficou com 1110,00; as outras 7 entregaram (1,5) antes e ficaram com 1111,00. Quebrou na primeira tentativa. [../resultados/x3a/20261204-132109-tom](../resultados/x3a/20261204-132109-tom/summary.txt) |
| Livro | Distributed Systems, 4ª ed., §5.2, p. 263–264 (premissa de FIFO); §8.4, p. 524–527 |

Rodar: `make demo SCENARIO=x3a` (AWS) ou `make demo-sim SCENARIO=x3a` (simulador). Definição: [`scenarios/x3a.yaml`](../../scenarios/x3a.yaml).
