# Como rodar o projeto, de ponta a ponta

Este guia leva de um computador sem nada instalado até os 13 cenários rodando. Há três caminhos; escolha pelo que você tem em mãos.

| Caminho | O que você precisa | O que você vê |
| --- | --- | --- |
| [A. Só olhar](#caminho-a--só-olhar-nada-para-instalar) | um navegador | as execuções feitas na AWS, já gravadas no repositório |
| [B. Tudo no seu computador](#caminho-b--tudo-no-seu-computador-só-python) | Python 3.12, git e make | os 332 testes e os 13 cenários num simulador, com o mesmo painel do vídeo |
| [C. Do seu computador, comandando 8 máquinas na AWS](#caminho-c--do-seu-computador-comandando-8-máquinas-na-aws) | o caminho B, uma conta do AWS Academy Learner Lab e, **instalados no seu computador**, Terraform, Ansible e AWS CLI | os 13 cenários em 8 máquinas reais, 4 na Virgínia e 4 no Oregon |

O protocolo que roda em B e em C é o mesmo código ([`src/tom/core`](../src/tom/core)). Muda só a rede: simulada em B, real em C.

Sistema operacional do seu computador: macOS ou Linux. No Windows, use o WSL. Todos os comandos deste guia são digitados no terminal do seu computador, na raiz do repositório.

Cada passo abaixo tem três partes: o **comando**, **o que aparece** quando deu certo e, quando houver, **se der erro**.

---

## O que roda onde

Em todos os caminhos, **você digita os comandos no terminal do seu computador**. Ninguém precisa entrar nas máquinas da AWS nem instalar nada nelas à mão.

- **Caminho B:** tudo acontece no seu computador. As réplicas são simuladas dentro de um único programa Python. Nada sai da sua máquina e nada é criado na AWS.
- **Caminho C:** o seu computador vira o painel de controle. As ferramentas (Terraform, Ansible, AWS CLI) ficam instaladas **nele**, e a partir dele criam e configuram, pela internet, 8 máquinas na AWS. As réplicas rodam lá; você continua digitando aqui.

```
 SEU COMPUTADOR                          AWS
┌───────────────────────────┐          ┌─ Virgínia (us-east-1) ─────────────────────┐
│ você digita: make ...     │          │ va-a   réplica 1 + runner e painel         │
│                           │  SSH     │ va-b   réplica 2                           │
│ instalados aqui:          │ ───────► │ va-c   réplica 3                           │
│  Python 3.12 e o projeto  │          │ va-d   réplica 4                           │
│  Terraform                │          └────────────────────────────────────────────┘
│  Ansible                  │          ┌─ Oregon (us-west-2) ───────────────────────┐
│  AWS CLI                  │          │ or-a .. or-d   réplicas 5 a 8              │
└───────────────────────────┘          └────────────────────────────────────────────┘
```

Quem faz o quê no caminho C:

| Peça | Onde fica | O que faz |
| --- | --- | --- |
| `make` | no seu computador | junta tudo: cada alvo chama as ferramentas abaixo na ordem certa |
| Terraform | no seu computador | pede à AWS para criar (ou apagar) as 8 máquinas |
| Ansible | no seu computador | entra em cada máquina por SSH e instala o Docker, o código e a réplica |
| AWS CLI | no seu computador | liga e desliga as máquinas |
| Réplica (`tom-node`) | em cada uma das 8 máquinas, num contêiner Docker | executa o protocolo e conversa com as outras sete |
| Runner e painel | na máquina `va-a` | disparam um cenário nas 8 réplicas, recolhem os resultados e desenham o painel |

O que acontece quando você roda `make demo SCENARIO=x1` no seu computador:

1. O `make` abre uma conexão SSH com `va-a`.
2. Em `va-a`, o runner manda as operações do cenário para as 8 réplicas e espera elas terminarem.
3. O resumo e o painel aparecem **no seu terminal**, pela conexão SSH.
4. As pastas novas de resultado são copiadas de `va-a` para `docs/resultados/` no seu computador.

O runner fica em `va-a`, e não no seu computador, porque as réplicas só aceitam comandos vindos de `va-a`, e porque assim a sua internet não entra na medição dos tempos.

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

## Caminho B — tudo no seu computador (só Python)

Cerca de cinco minutos. As 8 réplicas são simuladas dentro de um programa Python: não usa AWS, não precisa de internet depois da instalação e não cria nada fora da pasta do projeto.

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

Cada execução roda **um** cenário, o que você indicar em `SCENARIO=`. Os 13 identificadores são `i1 i2 i3 i4 x1 x2 x3a x3b x4 x5 x6 e1 e2`; o que cada um mostra está na [lista do README](../README.md#cenários).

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

- **Comando:** `make demo-sim-all`
- **O que aparece:** o mesmo formato, um cenário depois do outro, cada um precedido de uma linha `=== x1 ===`. O que observar em cada um está no [`docs/roteiro-video.md`](roteiro-video.md), bloco a bloco, na mesma ordem.
- **Onde ficam os arquivos:** em `resultados-sim/<cenário>/<data-hora>-<modo>/`, uma pasta que o git ignora. As execuções da AWS ficam separadas, em `docs/resultados/`.
- **Diferença para a AWS:** no simulador os tempos são fixos (35 ms entre regiões, entrega em 70 ms); na AWS são medidos (30 ms e cerca de 60 ms). A ordem das entregas, os saldos e os vereditos são os mesmos.

---

## Caminho C — do seu computador, comandando 8 máquinas na AWS

Você continua digitando tudo no terminal do seu computador. A diferença para o caminho B é que agora as réplicas rodam em 8 máquinas de verdade na AWS, criadas e configuradas a partir daqui. Veja [O que roda onde](#o-que-roda-onde).

Faça primeiro o caminho B: os comandos abaixo usam o mesmo ambiente `(.venv)` e a mesma pasta do projeto.

É preciso uma conta do **AWS Academy Learner Lab**. A infraestrutura foi escrita para ela: usa o perfil de instância `LabInstanceProfile` e as regiões `us-east-1` e `us-west-2`, as duas que o lab permite. Numa conta AWS comum seria preciso ajustar `iam_instance_profile` em [`infra/terraform/modules/region/main.tf`](../infra/terraform/modules/region/main.tf); isso não foi testado.

### C1. Instalar as ferramentas no seu computador (uma vez)

As três ferramentas abaixo são instaladas **no seu computador**, não na AWS. Nas máquinas da AWS, quem instala o que é preciso (Docker, git, o código) é o Ansible, sozinho, no passo C5.

| Ferramenta | Instalação no macOS | Para quê |
| --- | --- | --- |
| Terraform ≥ 1.5 | `brew install terraform` | cria e apaga as máquinas na AWS |
| Ansible | `brew install ansible` | entra em cada máquina por SSH e instala a réplica |
| AWS CLI v2 | `brew install awscli` | liga e desliga as máquinas |
| rsync e ssh | já vêm no sistema | conectam em `va-a` e trazem os resultados de volta |

No Linux, instale as mesmas quatro pelo gerenciador da distribuição ou pelas páginas oficiais de cada ferramenta.

### C2. Criar a chave SSH (uma vez)

Para o seu computador entrar nas máquinas da AWS é preciso um par de chaves SSH. Você não cria nem copia nada à mão: o comando abaixo cria o par, e o `make deploy` (passo C5) leva a parte pública para a AWS.

- **Comando:** `make keys`
- **O que acontece:** no seu computador, cria a pasta `~/.ssh` (se não existir) e dois arquivos dentro dela:

  | Arquivo | O que é | Para onde vai |
  | --- | --- | --- |
  | `~/.ssh/tom-demo` | chave privada | fica só no seu computador; não vai para o repositório nem para a AWS |
  | `~/.ssh/tom-demo.pub` | chave pública | o Terraform a registra nas duas regiões e a instala nas 8 máquinas |

- **O que aparece:** `criadas: ~/.ssh/tom-demo (privada) e ~/.ssh/tom-demo.pub (publica)`. Se os arquivos já existirem, aparece `ja existe` e nada é alterado.
- **Quem usa depois:** o Ansible, o `make demo`, o `make health` e os outros comandos que falam com as máquinas conectam como o usuário `ec2-user` usando a chave privada. Ela é criada sem senha, para que esses comandos não parem pedindo senha.
- **Por que não a chave do lab:** o Learner Lab oferece uma chave pronta (`vockey`), mas ela só existe na Virgínia, e o projeto usa também o Oregon.
- **Outro nome ou outra pasta:** acrescente `SSH_KEY=caminho` a todos os comandos, a começar por este: `make keys SSH_KEY=~/.ssh/minha-chave`, `make deploy SSH_KEY=~/.ssh/minha-chave` e assim por diante.
- **Cuidado:** use sempre a mesma chave com que as máquinas foram criadas. Se você apagar a chave privada, não entra mais nelas: rode `make destroy`, `make keys` e `make deploy` de novo.
- **Ao fim do trabalho:** depois do `make destroy`, os dois arquivos podem ser apagados.

### C3. Ligar o lab e colar as credenciais (a cada sessão, cerca de 4 horas)

1. Em awsacademy.instructure.com, abra o curso do **AWS Academy Learner Lab** → *Modules* → *Launch AWS Academy Learner Lab* → **Start Lab**, e espere o indicador ficar verde.
2. Clique em **AWS Details** → *AWS CLI: Show* e copie o bloco inteiro.
3. No seu computador, cole em `~/.aws/credentials`, **sob o cabeçalho `[aws-lab-ufg]`**, substituindo o bloco anterior se houver:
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
- **O que acontece:** do seu computador, o Terraform cria as 8 máquinas na AWS; depois o Ansible entra em cada uma por SSH, instala o Docker, baixa o código do GitHub e sobe a réplica; por último instala o runner e o painel em `va-a`.
- **O que aparece:** as mensagens do Terraform e do Ansible e, no fim, oito linhas, uma por réplica, terminando em `200`. Leva alguns minutos.
- **Se der erro no meio:** corrija a causa e rode `make deploy` de novo; ele continua de onde parou, sem recriar o que já existe.

O que cada etapa do `make deploy` faz está em [`infra/README.md`](../infra/README.md).

### C6. Rodar os cenários

Como no simulador, `make demo` roda **um** cenário por vez, o que você indicar. Para os 13 de uma vez, use `make demo-all`.

- **Comando:**
  ```
  make demo SCENARIO=x1                # um cenário
  make demo-all                        # os 13 em sequência, na ordem do vídeo
  make demo-all SCENARIOS="x3a x3b"    # só alguns, em sequência
  ```
- **O que acontece:** o seu computador conecta em `va-a` por SSH; de lá, o runner dispara o cenário nas 8 réplicas; o resultado volta para o seu terminal.
- **O que aparece:** os mesmos resumos e o mesmo painel do caminho B, agora com `alvo: aws` no resumo e tempos reais. O que observar em cada cenário está no [`docs/roteiro-video.md`](roteiro-video.md).
- **Onde ficam os arquivos:** cada execução cria uma pasta nova em `docs/resultados/<cenário>/<data-hora>-<modo>/`, copiada de `va-a` para o seu computador ao fim de cada execução.

Opcionais: `make measure` mede a latência entre todos os pares de máquinas; `make divergence SCENARIO=x1 RUNS=20` repete o cenário sem ordenação 20 vezes e conta quantas divergiram.

### C7. Pausar, retomar e apagar

| Situação | Comando | Efeito |
| --- | --- | --- |
| Terminou por hoje, ou a sessão do lab vai acabar | `make stop` | para as 8 instâncias |
| Nova sessão do lab | refazer o passo C3 e rodar `make wake` | liga as instâncias, relê os IPs novos e reconfigura tudo; termina com as oito linhas `200` |
| Fim do trabalho | `make destroy` | apaga tudo o que o Terraform criou |

Rode `make stop` sempre que terminar: instância ligada consome o crédito do lab.

---

## Todos os comandos `make`

Todos são digitados no seu computador, na raiz do repositório. `make demo`, `make demo-sim` e `make divergence` pedem o cenário em `SCENARIO=`; sem ele, mostram a lista e não rodam nada. A coluna "Onde age" diz o que cada um toca.

| Comando | O que faz | Onde age | Precisa das credenciais do lab? |
| --- | --- | --- | --- |
| `make help` | lista os alvos | seu computador | não |
| `make test` | roda os 332 testes | seu computador | não |
| `make lint` | confere estilo e tipos (ruff e mypy) | seu computador | não |
| `make demo-sim SCENARIO=x1` | roda **um** cenário no simulador e mostra o painel | seu computador | não |
| `make demo-sim-all` | roda os 13 cenários no simulador, em sequência | seu computador | não |
| `make keys` | cria o par de chaves SSH `~/.ssh/tom-demo` e `~/.ssh/tom-demo.pub`, se não existir | seu computador | não |
| `make check` | confere ferramentas, chave, credenciais e a tag no GitHub | seu computador (consulta a AWS e o GitHub) | sim |
| `make deploy` | cria as 8 máquinas e instala tudo nelas | AWS, a partir do seu computador | sim |
| `make wake` | liga as máquinas paradas, relê os IPs e reconfigura | AWS, a partir do seu computador | sim |
| `make stop` | para as 8 máquinas | AWS | sim |
| `make destroy` | apaga tudo o que foi criado | AWS | sim |
| `make health` | pergunta a cada réplica se está no ar | as 8 máquinas, via `va-a` | não |
| `make demo SCENARIO=x1` | roda **um** cenário nas 8 réplicas, mostra o painel e traz as pastas novas de resultado | as 8 máquinas, via `va-a` | não |
| `make demo-all` | roda os 13 cenários em sequência | as 8 máquinas, via `va-a` | não |
| `make divergence SCENARIO=x1 RUNS=20` | repete o cenário sem ordenação e conta as divergências | as 8 máquinas, via `va-a` | não |
| `make measure` | mede a latência entre todos os pares de máquinas | as 8 máquinas | não |
| `make runner` | reinstala só o runner e o painel em `va-a` e acerta as permissões da pasta de resultados | `va-a` | não |
| `make update REF=v0.1.x` | instala outra tag do código nas 8 máquinas | as 8 máquinas | sim |

Os comandos que não precisam das credenciais usam só a chave SSH. As máquinas têm de estar ligadas (`make deploy` ou `make wake`).

---

## Problemas e soluções

| Sintoma | Causa | Solução |
| --- | --- | --- |
| `make: python3: No such file or directory` ou `No module named pytest` | o ambiente não está ativado | `. .venv/bin/activate` (passo B3) |
| `No valid credential sources found` no Terraform | perfil não encontrado ou com outro nome | `aws configure list-profiles`; ajustar `AWS_LAB_PROFILE` ou o cabeçalho em `~/.aws/credentials` |
| `The config profile (...) could not be found` | nome do perfil digitado errado | conferir com `grep -n '^\[' ~/.aws/credentials` (mostra só os cabeçalhos) |
| `Error when retrieving token from sso: Token has expired` no `aws` | o `~/.aws/config` tem uma sessão SSO com o mesmo nome do perfil | usar sempre os alvos do `make`, que ignoram o SSO |
| `Permission denied (publickey)` no `make demo`, `make health` ou no Ansible | a chave em uso não é a mesma com que as máquinas foram criadas | usar a mesma `SSH_KEY` do `make deploy` (passo C2) |
| `missing SSH key ...: run make keys` no `make check` | a chave ainda não foi criada neste computador | `make keys` (passo C2) |
| `ExpiredToken` ou `RequestExpired` | a sessão do lab acabou (cerca de 4 h) | Start Lab de novo, recolar o bloco (passo C3) e `make wake` |
| `explicit deny ... policy/voc-cancel-cred` | credenciais de uma sessão do lab já encerrada | recolar o bloco novo no perfil (passo C3); se exportou chaves à mão no shell, `unset AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN` |
| `make deploy` falha depois de uma pausa | as instâncias existem mas estão paradas, com IPs novos | usar `make wake` |
| `ansible-playbook: command not found` | Ansible não instalado | instalar (passo C1) e repetir `make deploy` |
| Ansible falha em "Clock offset must stay under 5 ms" | o relógio da máquina ainda está sincronizando logo após ligar | esperar um minuto e repetir `make deploy` |
| `PermissionError: ... 'docs/resultados/<cenário>/...'` no `make demo` | a pasta de resultados em `va-a` ficou com dono `root` | `make runner` e repetir o cenário |
| `409` ao rodar um cenário | relógio do nó atrasado ou chamada lenta; o runner se recusa a disparar atrasado | repetir o cenário |
| `pathspec 'v0.1.x' did not match` no passo "Clone the fixed tag" | a tag pedida não existe no GitHub | usar a tag padrão do Makefile; para publicar outra versão, veja [`infra/README.md`](../infra/README.md) |
