# Resultados

Cada `make demo SCENARIO=<id>` grava uma pasta `<id>/<data-hora>-<modo>/` com `events.jsonl`, `summary.txt`, `result.json` e `spacetime.png` (ver `src/tom/report/README.md`). Data e hora em UTC.

| Arquivo | Conteúdo |
| --- | --- |
| `tabela-intra-inter.md` | a tabela dos slides, com a fonte de cada número |
| `latency-matrix.json` | latência de ida medida entre todos os pares (`make measure`) |
| `latency-rows/` | medições brutas por nó |
| `<id>/divergencia-*.json` | taxa de divergência sem ordenação em N execuções (`make divergence`) |

Execuções de referência (as que valem para o vídeo e os slides; todas com "invariantes: ok"):

| Cenário | Execução de referência |
| --- | --- |
| I1 | `i1/20261204-050110-naive`, `i1/20261204-050118-tom` |
| I2 | `i2/20261204-051204-naive`, `i2/20261204-051215-tom` |
| I3 | `i3/20261204-051238-tom` |
| I4 | `i4/20261204-051017-tom` |
| X1 | `x1/20261204-050744-naive`, `x1/20261204-050754-tom` |
| X2 | `x2/20261204-132052-tom` |
| X3a | `x3a/20261204-132109-tom` |
| X3b | `x3b/20261204-132126-tom` |
| X4 | `x4/20261204-051255-tom` |
| X5 | `x5/20261204-132143-tom` |
| X6 | `x6/20261204-051105-naive`, `x6/20261204-051114-tom` |
| E1 | `e1/20261204-051310-tom`, `e1/20261204-051327-tom-implicit` |
| E2 | `e2/20261204-132159-naive`, `e2/20261204-132210-tom` |

As primeiras execuções de X2, X3a, X5 e E2 (04/12, 05:10–05:14 UTC) ficam como histórico: mostraram três defeitos corrigidos na `v0.1.3` (expectativa fixa de 70 ms no X2, reordenação aleatória fraca demais no X3a, parada atrasada no X5) e o rótulo de veredito do E2.
