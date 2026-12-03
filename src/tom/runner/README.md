# `runner` — cenários, invariantes e métricas

Fica fora do protocolo. Lê um cenário em YAML (`scenarios/<id>.yaml`), executa num dos dois alvos e confere o resultado.

| Arquivo | O que faz |
| --- | --- |
| `scenario.py` | Formato do cenário (PRD §7): topologia, modos, carga (`workload` ou `burst`), rede, falhas e `expect` por modo |
| `sim_target.py` | Executa no simulador (testes) |
| `aws_target.py` | Executa nos nós reais pela API de controle: zera e confere todos, agenda as operações para `agora + 2 s`, espera ficar ocioso e coleta estado e eventos. Em `naive` repete até 5 vezes para garantir desordem reproduzível |
| `invariants.py` | Os seis invariantes do PRD §8 (ordem total, validade, integridade, FIFO por emissor, ordem de timestamp, convergência), mais prefixo sob falha e os dois da exclusão mútua; `check_expect` compara com o bloco `expect` |
| `metrics.py` | Resultado de uma execução e métricas: latência de entrega (p50/p99), pacotes por multicast, divergência, ordem de chegada diferente |
