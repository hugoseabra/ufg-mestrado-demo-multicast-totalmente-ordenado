# `sim` — simulador de eventos discretos (só testes)

Executa o mesmo `core` sobre uma rede de mentira, com tempo virtual em milissegundos. Tudo é determinístico: mesma semente, mesmo resultado. É o que permite testar os 13 cenários e 200 sementes aleatórias em segundos.

| Arquivo | O que faz |
| --- | --- |
| `network.py` | Fila de eventos com tempo virtual; cada envio chega depois do atraso que o `LinkShaper` sortear; conta pacotes |
| `cluster.py` | Um grupo de `Middleware` + `Account` ligados pela rede simulada; agenda operações e paradas de nó (X5) |
| `mutex_cluster.py` | O mesmo para a aplicação de exclusão mútua (E2) |

Nenhuma execução na AWS usa este pacote.
