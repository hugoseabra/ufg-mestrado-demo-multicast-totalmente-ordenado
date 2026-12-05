# Intra × inter-regional — medido na AWS

Execuções reais em 4 instâncias `t3.micro` na Virgínia (intra) e em 8 instâncias, 4 na Virgínia e 4 no Oregon (inter), em 4 de dezembro de 2026, com a tag `v0.1.3`/`v0.1.4`. Cada número aponta para o arquivo de onde veio.

| Métrica | Intra (4 nós, us-east-1) | Inter (8 nós, us-east-1 + us-west-2) | Fonte |
| --- | --- | --- | --- |
| Latência de ida entre nós (p50 do RTT TCP / 2) | 0,45 ms (0,33–0,60) | 0,45 ms dentro da região; **30,1 ms** entre regiões (27,6–31,1) | `latency-matrix.json` |
| Divergência sem ordenação, depósito e juros a 5 ms (N = 20) | **0 %** (20 × 1111,00) | **100 %** (20 × 1111,00 / 1110,00) | `i1/divergencia-*.json`, `x1/divergencia-*.json` |
| Latência de entrega com ordem total, no próprio emissor (p50) | 1,5 ms | 58,1 ms (va-a), 61,7 ms (or-a) | `i1/…-tom`, `x1/…-tom` |
| Vizinho a 0,45 ms do emissor espera | — | 61,8–65,8 ms (va-b: 63,6 ms); os nós do Oregon, 34,4–34,9 ms | `x2/20261204-132052-tom/events.jsonl` |
| Pacotes por multicast, sem ordenação | 3 = N − 1 | 7 = N − 1 | `i1/…-naive`, `x1/…-naive` |
| Pacotes por multicast, ordem total | **12** = N·(N − 1) | **56** = N·(N − 1) | `i1/…-tom`, `x1/…-tom` |
| Fila de retenção máxima | 1 (I1); 199 na rajada de 200 operações (I2) | 2 (X1); 4 (X6) | `result.json` de cada execução |
| Pacotes retidos pelo FIFO | 0 | 0 sem injeção; 1 com o primeiro pacote atrasado (X3b) | `x3b/20261204-132126-tom` |

Leitura:

- **Hipótese 1, a janela de divergência é a latência.** Com as duas operações separadas por 5 ms, a rede intra (0,45 ms) nunca inverte a ordem; a inter (30 ms) inverte sempre.
- **Hipótese 2, o custo é o caminho mais lento.** Com ordem total a entrega espera ida e volta até o nó mais distante: ~2 × 30 ms ≈ 60 ms, inclusive para o vizinho que está a menos de 1 ms. Os nós do Oregon entregam antes dos vizinhos da Virgínia.
- **Custo em mensagens.** N·(N − 1) pacotes por multicast com ACK explícito: 4× o modo sem ordenação na intra, 8× na inter.

Extras medidos:

| Extra | Resultado | Fonte |
| --- | --- | --- |
| E1, ACK implícito na rajada do I2 | 12,0 → 10,3 pacotes por multicast; latência p50 24,7 → 10,1 ms; fila máxima 195 → 82; mesma ordem total em todas as réplicas | `e1/20261204-051310-tom`, `e1/20261204-051327-tom-implicit` |
| E2, exclusão mútua com 8 nós | 168 mensagens = 8 × 3·(N − 1); sem coordenação, sobreposição na região crítica | `e2/20261204-132210-tom`, `e2/20261204-132159-naive` |

Observações: p99 só é diferente de p50 onde um emissor mandou várias mensagens (I2, E1); nos demais cenários cada emissor manda uma ou duas. A economia do E1 na AWS é menor que no simulador (5,46 pacotes por multicast) porque o nó só dispensa o ACK quando a próxima operação própria está a menos de 1 ms, e na rede real os ACKs costumam chegar depois de a rajada do nó acabar.
