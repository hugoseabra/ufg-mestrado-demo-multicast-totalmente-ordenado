# `app` — aplicação (camada de cima da Fig. 5.8)

A aplicação só vê mensagens já entregues pelo middleware, na ordem em que ele as entrega. Ela não sabe nada de relógios, filas ou ACKs.

| Arquivo | O que faz | Livro |
| --- | --- | --- |
| `account.py` | Conta replicada da Fig. 5.9: `deposit` e `interest` não comutam (1111,00 × 1110,00). Saldo em `Decimal` com 2 casas, `ROUND_HALF_UP`. Hash SHA-256 do log de entregas para comparar réplicas | §5.2, Fig. 5.9, p. 262 |
| `mutex.py` | Exclusão mútua com pedidos totalmente ordenados (`ENTER`, `ACK`, `RELEASE`). Custa 3·(N−1) mensagens por entrada e saída. Também traz o controle negativo sem coordenação | Nota 5.3 e Fig. 5.10, p. 264–266 |

Duas réplicas convergiram quando o hash do log e o saldo são iguais.
