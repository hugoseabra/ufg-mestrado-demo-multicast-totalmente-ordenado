# Como rodar o projeto, de ponta a ponta

Este guia leva de um computador sem nada instalado até os 13 cenários rodando. Há três caminhos; escolha pelo que você tem em mãos.

| Caminho | O que você precisa | O que você vê |
| --- | --- | --- |
| [A. Só olhar](#caminho-a--só-olhar-nada-para-instalar) | um navegador | as execuções feitas na AWS, já gravadas no repositório |
| [B. No seu computador](#caminho-b--no-seu-computador-só-python) | Python 3.12, git e make | os 332 testes e os 13 cenários no simulador, com o mesmo painel do vídeo |
| [C. Na AWS](#caminho-c--na-aws-8-máquinas-em-duas-regiões) | o caminho B, uma conta do AWS Academy Learner Lab, Terraform, Ansible e AWS CLI | os 13 cenários em 8 máquinas reais, 4 na Virgínia e 4 no Oregon |

O protocolo que roda em B e em C é o mesmo código ([`src/tom/core`](../src/tom/core)). Muda só a rede: simulada em B, real em C.

Sistema operacional: macOS ou Linux. No Windows, use o WSL. Todos os comandos rodam no terminal, na raiz do repositório.

Cada passo abaixo tem três partes: o **comando**, **o que aparece** quando deu certo e, quando houver, **se der erro**.

---

## Caminho A — só olhar (nada para instalar)

| Onde | O que tem |
| --- | --- |
| [`docs/resultados/README.md`](resultados/README.md) | a execução de referência de cada cenário na AWS |
| `docs/resultados/<cenário>/<execução>/` | `summary.txt` (resumo), `spacetime.png` (diagrama espaço-tempo), `events.jsonl` e `result.json` (dados brutos) |
| [`docs/resultados/tabela-intra-inter.md`](resultados/tabela-intra-inter.md) | os números medidos, com o arquivo de onde cada um veio |
| [`docs/cenarios/`](cenarios) | uma página por cenário: objetivo, resultado esperado e resultado medido |
| [`docs/roteiro-video.md`](roteiro-video.md) | o que observar na tela em cada cenário |

---

## Caminho B — no seu computador (só Python)

Cerca de cinco minutos. Não usa AWS nem cria nada fora da pasta do projeto.

### B1. Conferir o Python

- **Comando:** `python3.12 --version`
- **O que aparece:** `Python 3.12.x`
- **Se der erro:** instale o Python 3.12 pelo gerenciador do seu sistema (no macOS, `brew install python@3.12`). Versões anteriores à 3.12 não servem.

### B2. Baixar o código

- **Comando:**
  ```
  git clone https://github.com/hugoseabra/ufg-mestrado-demo-multicast-totalmente-ordenado.git
  cd ufg-mestrado-demo-multicast-totalmente-ordenado
  ```
- **O que aparece:** a pasta do projeto, com `README.md`, `Makefile`, `src/`, `scenarios/` e `docs/`.

### B3. Criar o ambiente e instalar

- **Comando:**
  ```
  python3.12 -m venv .venv
  . .venv/bin/activate
  pip install -e '.[dev]'
  ```
- **O que aparece:** a instalação termina sem erro em menos de um minuto, e o prompt passa a começar com `(.venv)`.
- **Importante:** ao abrir um terminal novo, rode `. .venv/bin/activate` de novo antes de qualquer `make`.

### B4. Rodar os testes

- **Comando:** `make test`
- **O que aparece:** `332 passed`, em cerca de 40 segundos. São os testes de unidade, os 13 cenários no simulador, 200 execuções aleatórias e um teste de integração que sobe 4 réplicas locais.

### B5. Rodar um cenário no simulador

- **Comando:** `make demo-sim SCENARIO=x1`
- **O que aparece:** primeiro o resumo de cada modo, depois o painel, com uma coluna por réplica. No X1, o bloco **sem ordenação** termina com saldos diferentes e o veredito *divergiram*; o bloco **ordem total**, com o mesmo saldo nas oito e *convergiram*:
  ```
  ╭──────────────────────────── sem ordenação ────────────────────────────╮
  │           va-a     va-b     va-c     va-d     or-a     or-b    ...    │
  │ chegada   1·1 1·5  1·1 1·5  1·1 1·5  1·1 1·5  1·5 1·1  1·5 1·1        │
  │ entrega   1·1 1·5  1·1 1·5  1·1 1·5  1·1 1·5  1·5 1·1  1·5 1·1        │
  │ saldo     1111.00  1111.00  1111.00  1111.00  1110.00  1110.00        │
  │ veredito: divergiram                                                  │
  ╰───────────────────────────────────────────────────────────────────────╯
  ╭───────────────────────────── ordem total ─────────────────────────────╮
  │ chegada   1·1 1·5  1·1 1·5  1·1 1·5  1·1 1·5  1·5 1·1  1·5 1·1        │
  │ entrega   1·1 1·5  1·1 1·5  1·1 1·5  1·1 1·5  1·1 1·5  1·1 1·5        │
  │ saldo     1111.00  1111.00  1111.00  1111.00  1111.00  1111.00        │
  │ veredito: convergiram                                                 │
  ╰───────────────────────────────────────────────────────────────────────╯
  ```
  Cada mensagem aparece como `timestamp·nó`: `1·5` é a mensagem de timestamp 1 enviada pelo nó 5 (or-a).

### B6. Rodar os 13 cenários

- **Comando:**
  ```
  for s in i1 x1 i2 x6 x2 x4 i4 i3 x3a x3b x5 e1 e2; do make demo-sim SCENARIO=$s; done
  ```
- **O que aparece:** o mesmo formato, um cenário depois do outro. O que observar em cada um está no [`docs/roteiro-video.md`](roteiro-video.md), bloco a bloco, na mesma ordem.
- **Onde ficam os arquivos:** em `resultados-sim/<cenário>/<data-hora>-<modo>/`, uma pasta que o git ignora. As execuções da AWS ficam separadas, em `docs/resultados/`.
- **Diferença para a AWS:** no simulador os tempos são fixos (35 ms entre regiões, entrega em 70 ms); na AWS são medidos (30 ms e cerca de 60 ms). A ordem das entregas, os saldos e os vereditos são os mesmos.

---

## Caminho C — na AWS (8 máquinas em duas regiões)

Faça primeiro o caminho B: os comandos abaixo usam o mesmo ambiente `(.venv)`.

É preciso uma conta do **AWS Academy Learner Lab**. A infraestrutura foi escrita para ela: usa o perfil de instância `LabInstanceProfile` e as regiões `us-east-1` e `us-west-2`, as duas que o lab permite. Numa conta AWS comum seria preciso ajustar `iam_instance_profile` em [`infra/terraform/modules/region/main.tf`](../infra/terraform/modules/region/main.tf); isso não foi testado.

### C1. Instalar as ferramentas (uma vez)

| Ferramenta | Instalação no macOS | Para quê |
| --- | --- | --- |
| Terraform ≥ 1.5 | `brew install terraform` | cria e apaga as instâncias |
| Ansible | `brew install ansible` | configura cada réplica por SSH |
| AWS CLI v2 | `brew install awscli` | liga e desliga as instâncias |
| rsync e ssh | já vêm no sistema | trazem os resultados de volta |

No Linux, instale as mesmas quatro pelo gerenciador da distribuição ou pelas páginas oficiais de cada ferramenta.

### C2. Criar a chave SSH (uma vez)

- **Comando:** `make keys`
- **O que aparece:** os arquivos `~/.ssh/tom-demo` e `~/.ssh/tom-demo.pub`. Se já existirem, nada muda.

### C3. Ligar o lab e colar as credenciais (a cada sessão, cerca de 4 horas)

1. Em awsacademy.instructure.com, abra o curso do **AWS Academy Learner Lab** → *Modules* → *Launch AWS Academy Learner Lab* → **Start Lab**, e espere o indicador ficar verde.
2. Clique em **AWS Details** → *AWS CLI: Show* e copie o bloco inteiro.
3. Cole em `~/.aws/credentials`, **sob o cabeçalho `[aws-lab-ufg]`**, substituindo o bloco anterior se houver:
   ```
   [aws-lab-ufg]
   aws_access_key_id=...
   aws_secret_access_key=...
   aws_session_token=...
   ```

As chaves não vão para o repositório. Para usar outro nome de perfil: `make <alvo> AWS_LAB_PROFILE=meu-perfil`.

### C4. Conferir tudo antes de criar as máquinas

- **Comando:** `make check`
- **O que aparece:** o ARN da sessão do lab e a linha `ok: tools, key, credentials for profile aws-lab-ufg and tag v0.1.6 on GitHub`.
- **Se der erro:** a mensagem diz o que falta (`missing: terraform`, por exemplo). Para erros de credencial, veja a [tabela de problemas](#problemas-e-soluções).

### C5. Criar e configurar as 8 máquinas

- **Comando:** `make deploy`
- **O que aparece:** o Terraform cria as 8 instâncias, o Ansible instala e sobe uma réplica em cada uma e, no fim, saem oito linhas, uma por nó, terminando em `200`. Leva alguns minutos.
- **Se der erro no meio:** corrija a causa e rode `make deploy` de novo; ele continua de onde parou, sem recriar o que já existe.

O que cada etapa do `make deploy` faz está em [`infra/README.md`](../infra/README.md).

### C6. Rodar os cenários

- **Comando:**
  ```
  make demo SCENARIO=x1      # um cenário
  make demo-all              # os 13, na ordem do vídeo
  ```
- **O que aparece:** os mesmos resumos e o mesmo painel do caminho B, agora com `alvo: aws` no resumo e tempos reais. O que observar em cada cenário está no [`docs/roteiro-video.md`](roteiro-video.md).
- **Onde ficam os arquivos:** cada execução cria uma pasta nova em `docs/resultados/<cenário>/<data-hora>-<modo>/`, trazida de volta para o seu computador.

Opcionais: `make measure` mede a latência entre todos os pares de máquinas; `make divergence SCENARIO=x1 RUNS=20` repete o cenário sem ordenação 20 vezes e conta quantas divergiram.

### C7. Pausar, retomar e apagar

| Situação | Comando | Efeito |
| --- | --- | --- |
| Terminou por hoje, ou a sessão do lab vai acabar | `make stop` | para as 8 instâncias |
| Nova sessão do lab | refazer o passo C3 e rodar `make wake` | liga as instâncias, relê os IPs novos e reconfigura tudo; termina com as oito linhas `200` |
| Fim do trabalho | `make destroy` | apaga tudo o que o Terraform criou |

Rode `make stop` sempre que terminar: instância ligada consome o crédito do lab.

---

## Problemas e soluções

| Sintoma | Causa | Solução |
| --- | --- | --- |
| `make: python3: No such file or directory` ou `No module named pytest` | o ambiente não está ativado | `. .venv/bin/activate` (passo B3) |
| `No valid credential sources found` no Terraform | perfil não encontrado ou com outro nome | `aws configure list-profiles`; ajustar `AWS_LAB_PROFILE` ou o cabeçalho em `~/.aws/credentials` |
| `The config profile (...) could not be found` | nome do perfil digitado errado | conferir com `grep -n '^\[' ~/.aws/credentials` (mostra só os cabeçalhos) |
| `Error when retrieving token from sso: Token has expired` no `aws` | o `~/.aws/config` tem uma sessão SSO com o mesmo nome do perfil | usar sempre os alvos do `make`, que ignoram o SSO |
| `ExpiredToken` ou `RequestExpired` | a sessão do lab acabou (cerca de 4 h) | Start Lab de novo, recolar o bloco (passo C3) e `make wake` |
| `explicit deny ... policy/voc-cancel-cred` | credenciais de uma sessão do lab já encerrada | recolar o bloco novo no perfil (passo C3); se exportou chaves à mão no shell, `unset AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN` |
| `make deploy` falha depois de uma pausa | as instâncias existem mas estão paradas, com IPs novos | usar `make wake` |
| `ansible-playbook: command not found` | Ansible não instalado | instalar (passo C1) e repetir `make deploy` |
| Ansible falha em "Clock offset must stay under 5 ms" | o relógio da máquina ainda está sincronizando logo após ligar | esperar um minuto e repetir `make deploy` |
| `PermissionError: ... 'docs/resultados/<cenário>/...'` no `make demo` | a pasta de resultados em `va-a` ficou com dono `root` | `make runner` e repetir o cenário |
| `409` ao rodar um cenário | relógio do nó atrasado ou chamada lenta; o runner se recusa a disparar atrasado | repetir o cenário |
| `pathspec 'v0.1.x' did not match` no passo "Clone the fixed tag" | a tag pedida não existe no GitHub | usar a tag padrão do Makefile; para publicar outra versão, veja [`infra/README.md`](../infra/README.md) |
