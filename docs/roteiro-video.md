# Roteiro de gravação do vídeo

Um bloco por cenário, na mesma ordem dos slides: as quatro afirmações e depois os extras. Em cada bloco: (1) o comando, (2) o que mostrar na tela, (3) uma narração sugerida em 2 a 4 frases, (4) a referência do livro. Os números citados são os medidos na AWS em 04/12/2026 ([`docs/resultados/`](resultados)); numa nova gravação eles variam pouco: confira no painel antes de falar.

Cada `make demo` imprime primeiro o resumo de cada modo (pacotes, fila máxima, latência, saldo por réplica) e, no fim, o painel com o estado final. Cenários comparativos mostram dois blocos, **sem ordenação** e **ordem total**; os de um modo só, um bloco. O E2 não tem painel: só os dois resumos e o diagrama.

Leitura do painel (uma coluna por réplica): **relógio** é o relógio de Lamport no fim da execução; **chegada** é a ordem em que as mensagens chegaram da rede; **fila**, a fila de retenção com os ACKs que faltam; **retidos FIFO**, pacotes que chegaram adiantados; **entrega**, a ordem em que a aplicação recebeu; **saldo**, a conta replicada. As mensagens aparecem como `ts·id` (timestamp de Lamport · processo). No rodapé, o veredito.

## Antes de gravar

1. Learner Lab: *Start Lab*, copiar o bloco *AWS CLI* para `~/.aws/credentials` sob `[aws-lab-ufg]` ([`como-rodar.md`](como-rodar.md), passo C3). A sessão do lab dura cerca de 4 h.
2. No Terminal, na raiz do repositório:
   ```
   make wake      # liga as 8 instâncias, relê os IPs, reconfigura
   make health    # 8 linhas "200"
   ```
3. Terminal em tela cheia, fonte grande. O `make demo` já usa o modo de gravação (`--record`): colunas compactas para caber os 8 nós.

Cada bloco abaixo roda **um** cenário, com `make demo SCENARIO=<id>`. Para rodar os 13 em sequência, na ordem deste roteiro: `make demo-all`.

Para ensaiar sem AWS, qualquer bloco funciona com `make demo-sim SCENARIO=<id>` (mesmo painel, tempos simulados); os 13 de uma vez, com `make demo-sim-all`.

É a primeira vez neste computador? O passo a passo completo, da instalação ao `make deploy`, está em [`como-rodar.md`](como-rodar.md).

Cada execução grava uma pasta nova em `docs/resultados/<cenário>/<data-hora>-<modo>/` (o comando imprime `gravado em …`). Os links de diagrama abaixo apontam para a execução de referência; na gravação, abra o `spacetime.png` da pasta que acabou de ser criada.

---

## Abertura — as oito máquinas

### 0. As máquinas respondem

1. `make health`
2. Oito linhas, uma por nó, todas com `200`.
3. "Antes dos cenários: são oito máquinas na AWS, quatro na Virgínia e quatro no Oregon, cada uma rodando uma réplica. Este comando pergunta a cada uma se está no ar. Todos os cenários a seguir rodam nelas, com a rede real entre as duas regiões."
4. Slide 12 da apresentação (implantação).

## Afirmações 1 e 2 — sem coordenação divergem; com ordem total convergem (slides 14 a 16)

### 1. I1 — Fig. 5.9 dentro de uma região

1. `make demo SCENARIO=i1`
2. Bloco **sem ordenação**: linha *saldo*, 1111,00 nas 4 colunas, veredito *convergiram*. Bloco **ordem total**: o mesmo resultado.
3. "Começo pelo caso que parece funcionar. Quatro réplicas na Virgínia, um depósito e, 5 ms depois, juros de 1 %. Sem nenhuma coordenação, as quatro chegam a 1111,00: a rede leva menos de meio milissegundo, então todas recebem as operações na mesma ordem. Repeti 20 vezes: nenhuma divergência."
4. §5.2, Fig. 5.9, p. 263.

### 2. X1 — a mesma conta entre Virgínia e Oregon (sem ordenação)

1. `make demo SCENARIO=x1`
2. Bloco **sem ordenação**: coluna *chegada* — `1·1 1·5` nas colunas `va-*`, `1·5 1·1` nas `or-*`. Linha *saldo*: 1111,00 na Virgínia, 1110,00 no Oregon. Veredito em vermelho: *divergiram*.
3. "Agora uma réplica em cada costa, como na figura do livro. Lá o depósito sai de San Francisco e os juros de Nova York; aqui, o depósito sai da Virgínia e os juros do Oregon, com os mesmos 5 ms de diferença. Mas a rede entre as regiões leva 30 ms, maior que a diferença: cada lado recebe primeiro a sua operação. A Virgínia aplica depósito e depois juros, 1111; o Oregon, juros e depois depósito, 1110. Em 20 execuções, divergiu nas 20."
4. §5.2, Fig. 5.9, p. 263.

### 3. X1 — com ordem total

1. (mesma execução; bloco **ordem total**)
2. Linha *chegada*: a mesma desordem do bloco sem ordenação. Linha *entrega*: `1·1 1·5` em **todas** as 8 colunas. Saldo 1111,00 nas 8, veredito *convergiram*. No resumo acima do painel: *pacotes por multicast: 56.0*.
3. "Com o algoritmo do livro, as mensagens continuam chegando em ordens diferentes — a rede é a mesma. O que muda é a entrega: cada réplica segura a mensagem numa fila ordenada pelo relógio de Lamport e só entrega quando todos confirmaram. Todas entregam na mesma ordem e convergem. O preço aparece no resumo: 56 pacotes por operação, N vezes N menos um."
4. §5.2, p. 264.

### 4. I2 — rajada

1. `make demo SCENARIO=i2`
2. O painel deste cenário é longo: cada coluna lista as 200 mensagens. Mostre os resumos e role até o fim de cada bloco para ver o saldo e o veredito. Bloco **sem ordenação**: saldos diferentes entre colunas, *divergiram*. Bloco **ordem total**: *convergiram*; no resumo, *fila máxima: 199*.
3. "Mesmo numa rede de meio milissegundo, se as operações forem simultâneas a ordem se perde: 200 operações ao mesmo tempo e, sem ordenação, as réplicas divergem. Com ordem total, convergem — a fila chega a 199 mensagens esperando confirmação."
4. §5.2, p. 262–264.

### 5. X6 — chegada diferente, entrega igual (Fig. 8.29)

1. `make demo SCENARIO=x6`
2. Bloco **ordem total**, linha *chegada*: na Virgínia `1·1 2·1 1·5 2·5`, no Oregon `1·5 2·5 1·1 2·1`. Linha *entrega*: `1·1 1·5 2·1 2·5` nas 8, saldo 1184,73 nas 8. Bloco **sem ordenação**: 1184,22 na Virgínia × 1182,71 no Oregon.
3. "Duas réplicas enviam duas mensagens cada. Cada região recebe primeiro as suas. Sem ordenação, os saldos se separam. Com ordem total, a entrada continua diferente em cada máquina, mas a saída é a mesma — e a ordem de cada emissor é respeitada: m1 antes de m2, m3 antes de m4."
4. §8.4, Fig. 8.28–8.30, p. 525–526.

## Afirmação 3 — o custo é o caminho mais lento (slides 17 e 18)

### 6. X2 — o custo é o caminho mais lento

1. `make demo SCENARIO=x2`
2. No diagrama [`x2/…/spacetime.png`](resultados/x2/20261204-132052-tom/spacetime.png): as entregas (quadrados vermelhos) no Oregon vêm **antes** das entregas na Virgínia. Números da execução de referência: va-b, a 0,45 ms de va-a, entrega em 63,6 ms (vizinhos: 61,8 a 65,8 ms); or-a em 34,4 ms (Oregon: 34,4 a 34,9 ms); o próprio va-a, em 68,4 ms. O resumo só mostra a latência do emissor; os tempos por máquina se leem no diagrama.
3. "Um detalhe que surpreende: va-a manda uma mensagem e o vizinho dela, a menos de um milissegundo, só entrega mais de 60 ms depois — depois do Oregon. Ele precisa do ACK do Oregon, e isso é uma ida e volta de 30 ms para cada lado. Com ordem total, todo mundo anda no passo do enlace mais lento."
4. §5.2, p. 264.

### 7. X4 — um enlace lento

1. `make demo SCENARIO=x4`
2. No resumo, *latência de entrega no próprio emissor*: nó 1 (va-a) ~1660 ms, contra 58 ms no X1; nó 2 (va-b) ~856 ms.
3. "Basta um enlace ruim. Pus 800 ms entre va-a e or-a. A mensagem de va-a precisa do ACK de or-a: a entrega sobe de 58 ms para mais de um segundo e meio — e a mensagem de va-b, que nem usa esse enlace, também espera, porque a ordem total obriga."
4. §5.2, p. 264.

## Afirmação 4 — cada mecanismo conta (slides 19 e 20)

### 8. I4 — o slide 14 em máquinas reais

1. `make demo SCENARIO=i4`
2. No painel: linha *relógio* com os valores finais (15, 15, 15 e 14 na execução de referência); *chegada* e *entrega* `6·1` nas 4 colunas, ou seja, m1 com timestamp 6. Os ACKs não aparecem no painel nem no resumo: abrir o diagrama [`docs/resultados/i4/…/spacetime.png`](resultados/i4/20261204-051017-tom/spacetime.png), que mostra m1 = 6, Ack(P2) = 8, Ack(P3) = 11, Ack(P4) = 14.
3. "Este é o exemplo do slide 14, com os relógios iniciais 5, 4, 8 e 7. Atrasei de propósito alguns enlaces para que os ACKs cheguem antes da própria mensagem em P3 e em P4. Os valores saem iguais aos do slide: 6, 8, 11 e 14. A implementação guarda o ACK mesmo antes de a mensagem chegar."
4. §5.2, p. 262–264; slide 14 da disciplina.

### 9. I3 — empate de timestamp

1. `make demo SCENARIO=i3`
2. *Entrega*: `6·2 6·3` em todas as colunas.
3. "Dois processos mandam mensagens com o mesmo timestamp, 6. O empate é desfeito pelo identificador do processo: todos entregam primeiro a do processo 2. É o que torna a ordem total."
4. §5.2, p. 262 (desempate por ⟨ts, id⟩).

### 10. X3a — sem FIFO, a ordem total quebra

1. `make demo SCENARIO=x3a`
2. Coluna *va-a*: *entrega* `12·1 1·5`; as outras 7: `1·5 12·1`. Saldo de va-a 1110,00, demais 1111,00; veredito *divergiram*.
3. "O algoritmo depende de canais FIFO. Aqui desliguei o FIFO do middleware e atrasei o primeiro pacote de or-a para va-a, a mensagem m5. O ACK de or-a passa na frente dela. va-a recebe o ACK, acha que já ouviu todo mundo e entrega m1 — que tem timestamp maior — antes de m5. A ordem total quebrou."
4. §5.2, p. 264 (premissa de FIFO).

### 11. X3b — com FIFO, a mesma rede funciona

1. `make demo SCENARIO=x3b`
2. Linha *retidos FIFO*: 1 em va-a. *Entrega* `1·5 12·1` nas 8, veredito *convergiram*.
3. "Mesma rede, mesmo atraso, FIFO ligado. O ACK de or-a chega antes de m5, mas o buffer FIFO vê que falta um número de sequência e o segura. Quando m5 chega, os dois são liberados na ordem certa. É esse mecanismo que dá a garantia que o argumento de corretude precisa."
4. §5.2, p. 264; §8.4, p. 525.

### 12. X5 — um nó para

1. `make demo SCENARIO=x5`
2. Coluna *entrega*: só a primeira operação, nas 8 réplicas. As duas operações depois da falha ficam na *fila* e não saem. No resumo: *entregas: 1* em todos, *(parado)* no nó 6. Atenção: o veredito aparece como *convergiram*, porque os logs das réplicas vivas são iguais; o que mostra o travamento é a *chegada* com três mensagens contra a *entrega* com uma, e a *fila* com `faltam 6`.
3. "O livro supõe que nenhum processo falha. Aqui, or-b para aos 150 ms. A primeira operação, de antes da falha, foi entregue por todos. As seguintes ficam presas para sempre: ninguém recebe o ACK de or-b. Os logs continuam consistentes — ninguém entregou nada errado —, mas o sistema parou. Tratar falhas é o assunto da sincronia virtual, fora do escopo."
4. §5.2, p. 264 (premissas); §8.4.

## Extras (slide 22)

### 13. E1 — ACK implícito

1. `make demo SCENARIO=e1`
2. O que interessa são os dois resumos (o painel, longo como o do I2, vem depois): *pacotes por multicast* 12,0 → 10,3; latência p50 24,7 → 10,1 ms; fila máxima 195 → 82.
3. "O livro deixa como exercício: não é preciso ACK explícito se o processo vai mandar uma mensagem própria logo em seguida — ela tem timestamp maior e serve de confirmação. Na rajada, isso tira pacotes da rede e reduz a espera pela metade. A ordem continua total em cada execução."
4. §5.2, exercício da p. 264; slide 13 da disciplina.

### 14. E2 — exclusão mútua

1. `make demo SCENARIO=e2`
2. Resumo **sem ordenação**: *exclusão mútua violada*. Resumo **ordem total**: *exclusão mútua respeitada*, *pacotes: 168*. Diagrama [`e2/…-tom/spacetime.png`](resultados/e2/20261204-132210-tom/spacetime.png): os triângulos de entrada na região crítica não se sobrepõem.
3. "O mesmo mecanismo resolve a exclusão mútua: os oito nós pedem a região crítica ao mesmo tempo e entram um por vez, na ordem dos relógios. Custa 3 vezes N menos um mensagens por entrada: 21 com 8 nós, 168 no total. Sem coordenação, vários entram juntos."
4. §5.2, Nota 5.3 e Fig. 5.10, p. 264–266.

---

## Depois de gravar

```
make stop      # para as 8 instâncias
git add docs/resultados && git commit -m "results: recording session" && git push
```
