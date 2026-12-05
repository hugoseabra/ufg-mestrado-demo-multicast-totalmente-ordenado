# Multicast totalmente ordenado com relógios de Lamport

Trabalho final da disciplina de Sistemas Distribuídos (mestrado, UFG), de Hugo Seabra. Implementa em Python o multicast totalmente ordenado de *Distributed Systems* (van Steen e Tanenbaum, 4ª ed., §5.2, p. 262–266) e o executa em ambiente distribuído real: 8 instâncias EC2, uma réplica por máquina, quatro na Virgínia e quatro no Oregon.

## O problema

Uma conta bancária replicada em duas costas recebe, ao mesmo tempo, um depósito de US$ 100 e juros de 1 % (Fig. 5.9, p. 263). Cada réplica aplica primeiro a operação que chegou antes. Uma termina com 1111,00, a outra com 1110,00. As operações não comutam, então as réplicas só convergem se todas as aplicarem **na mesma ordem**.

## O algoritmo (§5.2, p. 264)

1. Cada processo tem um relógio de Lamport: `C ← C + 1` ao enviar; `C ← max(C, ts) + 1` ao receber.
2. O emissor carimba a mensagem com `(ts, id)`, guarda na própria fila e a envia a todos.
3. Quem recebe guarda na fila (ordenada por `(ts, id)`) e manda um ACK a todos.
4. A mensagem da cabeça da fila é entregue à aplicação quando todos os outros processos a reconheceram.

Funciona porque os canais são FIFO: quando chega o ACK de Pk, tudo o que Pk mandou antes já chegou, então nenhuma mensagem de timestamp menor ainda está a caminho. Todas as filas ficam iguais e todas as réplicas entregam na mesma ordem.

## O que foi medido na AWS

| | Intra (4 nós, Virgínia) | Inter (8 nós, Virgínia + Oregon) |
| --- | --- | --- |
| Latência de ida | 0,45 ms | 30,1 ms entre regiões |
| Divergência sem ordenação, 20 execuções | 0 % | 100 % |
| Entrega com ordem total | 1,5 ms | cerca de 60 ms, inclusive no vizinho a < 1 ms |
| Pacotes por multicast | 12 = N·(N−1) | 56 = N·(N−1) |

Tabela completa, com a fonte de cada número: [`docs/resultados/tabela-intra-inter.md`](docs/resultados/tabela-intra-inter.md).

## Camadas → pastas

Cada nó tem as três camadas da Fig. 5.8 (p. 262). O protocolo inteiro mora no middleware, que é código puro: o mesmo código roda no simulador dos testes e nas instâncias EC2.

| Camada | Pasta | O que tem |
| --- | --- | --- |
| Aplicação | [`src/tom/app`](src/tom/app) | conta replicada, exclusão mútua |
| Middleware | [`src/tom/core`](src/tom/core) | relógio, FIFO, fila de retenção; modos sem ordenação (`naive`) e ordem total (`tom`, de *totally ordered multicast*) |
| Rede | [`src/tom/net`](src/tom/net) | TCP entre réplicas, modelador de enlace, medição de latência |
| Processo de uma réplica | [`src/tom/node`](src/tom/node) | junta as três camadas e expõe a API de controle |
| Fora do protocolo | [`src/tom/runner`](src/tom/runner), [`src/tom/report`](src/tom/report), [`src/tom/panel`](src/tom/panel), [`src/tom/sim`](src/tom/sim) | cenários e invariantes, relatórios, painel do vídeo, simulador |
| Infraestrutura | [`infra`](infra) | Terraform (8 instâncias, duas regiões) e Ansible |

Cada pasta tem um README explicando suas peças.

## Cenários

| Id | Cenário | Doc |
| --- | --- | --- |
| I1 | Fig. 5.9 dentro de uma região | [i1](docs/cenarios/i1.md) |
| I2 | Rajada de operações concorrentes | [i2](docs/cenarios/i2.md) |
| I3 | Mesmo timestamp: desempate por id | [i3](docs/cenarios/i3.md) |
| I4 | Slide 14: ACKs antes da mensagem | [i4](docs/cenarios/i4.md) |
| X1 | Fig. 5.9 entre regiões | [x1](docs/cenarios/x1.md) |
| X2 | O custo é o caminho mais lento | [x2](docs/cenarios/x2.md) |
| X3a | Sem FIFO, a ordem total quebra | [x3a](docs/cenarios/x3a.md) |
| X3b | Com FIFO, a ordem se mantém | [x3b](docs/cenarios/x3b.md) |
| X4 | Um enlace lento atrasa todos | [x4](docs/cenarios/x4.md) |
| X5 | Um nó para: ninguém entrega mais | [x5](docs/cenarios/x5.md) |
| X6 | Fig. 8.29: chegada diferente, entrega igual | [x6](docs/cenarios/x6.md) |
| E1 | Extra: ACK implícito | [e1](docs/cenarios/e1.md) |
| E2 | Extra: exclusão mútua | [e2](docs/cenarios/e2.md) |

## Como rodar

O passo a passo completo, de um computador sem nada instalado até os 13 cenários rodando, está em **[`docs/como-rodar.md`](docs/como-rodar.md)**. São três caminhos:

| Caminho | O que você precisa | O que você vê |
| --- | --- | --- |
| A. Só olhar | um navegador | as execuções na AWS já gravadas em [`docs/resultados/`](docs/resultados) |
| B. Tudo no seu computador | Python 3.12, git e make | os 332 testes e os 13 cenários num simulador, com o mesmo painel do vídeo |
| C. Do seu computador, comandando 8 máquinas na AWS | o caminho B, uma conta do AWS Academy Learner Lab e, instalados no seu computador, Terraform, Ansible e AWS CLI | os 13 cenários em 8 máquinas reais |

Nos três caminhos os comandos são digitados no terminal do seu computador; no caminho C, é dele que as máquinas da AWS são criadas e comandadas. O guia tem um desenho de [o que roda onde](docs/como-rodar.md#o-que-roda-onde) e a tabela de [todos os comandos `make`](docs/como-rodar.md#todos-os-comandos-make).

O caminho B em quatro linhas:

```
python3.12 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
make test                      # 332 testes, cerca de 40 s
make demo-sim SCENARIO=x1      # um cenário no simulador, com o painel
```

## Documentos

| Documento | Para quê |
| --- | --- |
| [`docs/como-rodar.md`](docs/como-rodar.md) | como rodar o projeto de ponta a ponta: só olhar, no seu computador ou na AWS |
| [`docs/roteiro-video.md`](docs/roteiro-video.md) | roteiro de gravação do vídeo: o que observar na tela em cada cenário |
| [`infra/README.md`](infra/README.md) | como a infraestrutura na AWS é montada (Terraform e Ansible) |
| [`docs/resultados/`](docs/resultados) | execuções na AWS, com eventos, resumos e diagramas espaço-tempo |
| [`docs/superpowers/specs/`](docs/superpowers/specs) | design (decisões sobre o PRD) |
| [`docs/superpowers/plans/`](docs/superpowers/plans) | plano de implementação |

## Limites

O algoritmo supõe que nenhuma mensagem se perde, que os canais são FIFO e que **nenhum processo falha** (p. 264). O cenário X5 mostra o que acontece quando um processo para: ninguém entrega mais nada. Lidar com falhas e com mudança de grupo é a sincronia virtual (§8.4), fora do escopo deste trabalho.
