# `net` — rede (camada de baixo da Fig. 5.8)

Leva pacotes de um nó a outro. Não decide ordem de entrega; isso é papel do `core`.

| Arquivo | O que faz | Onde é usado |
| --- | --- | --- |
| `tcp.py` | Uma conexão TCP persistente por par ordenado de nós, um pacote JSON por linha. Reconecta com espera de 0,1 a 2 s e não perde o que estava na fila; um reenvio duplicado é descartado pelo FIFO do receptor | EC2 (§8.4, p. 527: multicast como envios ponto a ponto confiáveis) |
| `shaper.py` | Modelador de enlace: atraso de ida por enlace, jitter e reordenação, sempre com semente fixa. Traz as matrizes de latência aproximadas (1 ms intra, 35 ms Virgínia–Oregon) e lê a matriz medida na AWS | Simulador; na AWS só nos cenários "com injeção" |
