# Design — Demo de Multicast Totalmente Ordenado

Data: 2026-12-03 · Autor: Hugo Seabra · Base: [PRD](https://claude.ai/artifact/XsFRHT9ScrQihsxxisrZaQ) (rev 126)

Este documento não repete o PRD. Ele registra a intenção, o que mudou em 03/12/2026 e as decisões que valem por cima do PRD. Onde este documento não fala, vale o PRD.

## 1. Intenção e porquê

Trabalho final da disciplina de Sistemas Distribuídos (mestrado, UFG), individual. Implementar em Python o multicast totalmente ordenado com relógios de Lamport (Distributed Systems, 4ª ed., §5.2, p. 262–264) e mostrá-lo rodando em ambiente distribuído real na AWS (Virgínia e Oregon). O enunciado exige ambiente distribuído.

A banca precisa ver quatro coisas (PRD §1): sem coordenação as réplicas divergem; com ordem total convergem; o custo é o caminho mais lento; cada mecanismo é necessário.

## 2. O que mudou em 03/12/2026

| Antes (PRD) | Agora |
| --- | --- |
| Demo ao vivo na AWS durante a apresentação | Sem demo ao vivo. Entrega = repositório GitHub + vídeo + slides |
| Plano B (vídeo, modo reprodução) para falhas da sala | O vídeo é a entrega principal da execução; plano B sai do escopo |
| Duração da demo em aberto | Slides para 20 min. Vídeo entregue à parte, sem limite de tempo |
| Roteiro de 6 passos ao vivo | Vídeo cobre todos os 13 cenários (11 do protocolo + E1 e E2), na ordem do roteiro (PRD §13) |

Hugo grava o vídeo e narra. O sistema precisa tornar isso fácil e didático.

## 3. Entregas e critérios de aceite

| Entrega | Aceita quando |
| --- | --- |
| Repositório GitHub | README geral; `docs/cenarios/<id>.md` por cenário; estrutura espelha as camadas; `make test` passa inteiro |
| Execução na AWS | Os 13 cenários (I1–I4, X1–X6 com X3a/X3b, E1, E2) rodam na AWS com `make demo SCENARIO=<id>`; os marcados "Teste" no PRD rodam na AWS com injeção pelo modelador de enlace |
| Roteiro de gravação | `docs/roteiro-video.md`, um bloco por cenário (formato na seção 6) |
| Artefatos para os slides | Diagramas espaço-tempo PNG por execução e a tabela intra × inter medida na AWS, gravados em `docs/resultados/` |
| Slides (20 min, PDF) | Cobrem problema, algoritmo, camadas, cinco mecanismos, AWS, resultados medidos, limitações e como seriam resolvidas (PRD §3) |

## 4. Objetivos, não-objetivos e anti-objetivos

Objetivos: tudo o que o PRD §3 põe "dentro do escopo", agora com todos os cenários executáveis na AWS.

Não-objetivos (novos):
- Painel com legendas didáticas ou pausas por etapa. A explicação fica na narração do Hugo, guiada pelo roteiro.
- Plano B de apresentação e ensaio cronometrado de demo ao vivo.
- Página web (já fora no PRD).

Anti-objetivos (o que tornaria o trabalho um fracasso mesmo funcionando):
- Um cenário cujo resultado depende da sorte. Todo cenário comparativo precisa mostrar a desordem em `naive` de forma reproduzível (runner repete se as chegadas coincidirem; injeção com semente fixa).
- Números nos slides que não vieram de execução real na AWS.
- Código na AWS diferente do código testado (núcleo puro, PRD §6).

## 5. Abordagens consideradas

| Abordagem | Troca | Decisão |
| --- | --- | --- |
| A. Núcleo primeiro (fases do PRD §12) | AWS só aparece após fases 1–2; o que vai para a nuvem já chega testado | **Escolhida por Hugo** |
| B. AWS primeiro com protocolo mínimo | Riscos de infra cedo; depuração do protocolo na nuvem, mais lenta | Rejeitada |
| C. Docker Compose local antes da AWS | Ensaio sem gastar crédito; uma configuração a mais para manter | Rejeitada |

## 6. Decisões do Hugo

- Ambiente: AWS real, duas regiões, como no PRD §10.
- Didática: a narração explica. O painel mostra estado (chegada, fila, retidos FIFO, entrega, saldo) e o veredito, sem legendas por etapa.
- Vídeo: os 13 cenários, extras E1 e E2 incluídos.
- Roteiro de gravação: um bloco por cenário, com:
  1. comando exato (`make demo SCENARIO=x1`);
  2. o que observar na tela (qual coluna, qual número);
  3. narração sugerida, em 2 a 4 frases;
  4. referência do livro (seção e página).
- Repositório: README geral + `docs/cenarios/<id>.md` por cenário, com objetivo, mecanismo comprovado, resultado esperado e referência do livro, no mesmo estilo de tabela do PRD.
- Execução na AWS: o Claude roda Terraform, Ansible e `make` pelo shell do Mac do Hugo conectado à sessão. A cada sessão do Learner Lab, Hugo inicia o lab e passa as credenciais; nada de credencial no repositório nem em memória.
- Repositório público: as instâncias clonam uma tag fixa do GitHub, garantindo que o código na AWS é o testado.
- Escopo: os 13 cenários são obrigatórios na AWS, sem cortes, mesmo se o prazo apertar.

## 7. Decisões do Claude (Hugo pode corrigir)

- Elastic IP sai. `make wake` religa os nós, relê os IPs e regrava inventário e lista de pares. Motivo: com tudo parado os 8 EIPs custam cerca de US$ 29/mês, quase 60% do crédito de US$ 50.
- I4 na AWS com injeção usa atrasos por enlace na casa de centenas de ms, muito maiores que o jitter real, para reproduzir a ordem de chegada do slide 14 de forma determinística.
- E2 define o controle negativo "sem coordenação" como: o nó entra na região crítica assim que pede. O runner dispara os 8 pedidos no mesmo instante.
- Slide 15: segue a proposta do PRD §15 (uma só regra de relógio, a do slide 14) e anota a diferença de 1 em relação ao slide 16 no teste, no doc do cenário e nos slides.
- O painel ganha um modo de gravação: fonte e largura ajustadas para tela cheia e, na inter-regional, colunas compactas para caber os 8 nós.
- I1 fica fora da regra de repetição: ele é o passo "parece funcionar", e `naive` coincidir com `tom` na intra é o resultado esperado. Nos demais cenários comparativos, o critério de desordem é "a ordem de chegada difere entre réplicas" (o saldo não precisa divergir), com no máximo 5 tentativas; se não aparecer, o runner avisa e o cenário cai para injeção com semente fixa. I2 força a divergência pela rajada.
- Cada `make demo` grava eventos, resumo e PNG em `docs/resultados/<cenário>/<timestamp>/`, para Hugo escolher a execução que vai para o vídeo e para os slides.

## 8. Restrições

- AWS Academy Learner Lab: só us-east-1 e us-west-2, t3.micro, sem IAM próprio, `vockey` só em us-east-1, US$ 50 de crédito (PRD §10).
- Push no GitHub sai do Mac do Hugo (usuário hugoseabra). O repositório precisa estar clonado e a pasta conectada a esta sessão antes de escrever código.
- Código em inglês; documentação, roteiro e slides em português.
- Python 3.12; núcleo só com a biblioteca padrão.

## 9. Fica para quem constrói

Estrutura interna de módulos, formato exato dos arquivos de evento, layout do painel dentro do que a seção 6 pede, nomes de targets do Makefile além dos citados, desenho do diagrama PNG no estilo do slide 14.

## 10. Ainda em aberto

- Duração da sessão do Learner Lab (afeta só a logística de gravação).
- Data da entrega.
