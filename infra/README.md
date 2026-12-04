# Implantação na AWS (AWS Academy Learner Lab)

Oito instâncias EC2 `t3.micro`, uma réplica por máquina: quatro na Virgínia (`us-east-1`, nós 1–4, `va-a` a `va-d`) e quatro no Oregon (`us-west-2`, nós 5–8, `or-a` a `or-d`), uma por zona de disponibilidade. O Terraform cria as máquinas; o Ansible instala e configura cada réplica; o `make` junta tudo.

Todos os comandos rodam **no Terminal do seu computador**, a partir da raiz do repositório.

## 1. Pré-requisitos (uma vez)

| Ferramenta | Instalação (macOS) | Para quê |
| --- | --- | --- |
| Terraform ≥ 1.5 | `brew install terraform` | cria e destrói as instâncias |
| Ansible | `brew install ansible` | configura cada réplica por SSH |
| AWS CLI v2 | `brew install awscli` | liga e desliga as instâncias (`make wake`, `make stop`) |
| PyYAML | `pip3 install pyyaml` | o Makefile lê o inventário |
| rsync, ssh | já vêm no macOS | trazem os resultados de `va-a` |

Chave SSH usada pelo Terraform e pelo Ansible (o `vockey` do lab só existe na Virgínia, por isso usamos uma chave própria importada nas duas regiões):

```
make keys        # cria ~/.ssh/tom-demo e ~/.ssh/tom-demo.pub, se ainda não existirem
```

## 2. Credenciais do lab (a cada sessão, ~4 h)

1. Em awsacademy.instructure.com, abra o curso do **AWS Academy Learner Lab** → *Modules* → *Launch AWS Academy Learner Lab* → **Start Lab** e espere o indicador ficar verde.
2. Clique em **AWS Details** → *AWS CLI: Show* e copie o bloco inteiro.
3. Cole em `~/.aws/credentials` **sob o cabeçalho `[aws-lab-ufg]`** (substituindo o bloco anterior, se houver):

   ```
   [aws-lab-ufg]
   aws_access_key_id=...
   aws_secret_access_key=...
   aws_session_token=...
   ```

O nome do perfil pode ser outro: `make <alvo> AWS_LAB_PROFILE=meu-perfil`.

Nada disso vai para o repositório. Quem lê as chaves é `scripts/with-aws.sh`: exporta `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` e `AWS_SESSION_TOKEN` só para o comando que está rodando (o perfil tem prioridade sobre chaves exportadas no shell, que costumam ser de uma sessão já encerrada), desliga o `AWS_PROFILE` (para não usar uma sessão SSO com o mesmo nome no `~/.aws/config`), define `AWS_REGION=us-east-1` e libera o SSH apenas para o IP público da sua máquina (`TF_VAR_operator_cidr`).

Conferir tudo de uma vez:

```
make check       # ferramentas, chave SSH e credenciais; imprime o ARN da sessão do lab
```

## 3. Primeira implantação

```
make deploy
```

Etapas: `make check` → `terraform apply` (8 instâncias, 2 pares de chave, 2 grupos de segurança, 4 regras, o inventário em `infra/ansible/inventory.yml`) → `site.yml` (espera o SSH, instala Docker e git, confere o NTP com diferença < 5 ms, clona a tag `REF`, gera a imagem e sobe o serviço `tom-node`) → `panel.yml` (runner e painel em `va-a`) → `make health`.

O código nas máquinas é sempre o de uma **tag** do repositório público (`REF`, padrão no Makefile). Para trocar a versão numa frota já no ar: crie e envie a tag (`git tag v0.1.3 && git push origin v0.1.3`) e rode `make update REF=v0.1.3` (reclona, refaz a imagem, reinicia os nós e reinstala o runner em `va-a`).

Regras de rede: porta 7000 (protocolo) aberta só entre os 8 nós; 7100 (API de controle) só para `va-a`, onde rodam o runner e o painel; 22 só para o seu IP.

## 4. Gravar os cenários

```
make measure                 # matriz de latência real -> docs/resultados/latency-matrix.json
make demo SCENARIO=i1        # roda em va-a com o painel e traz docs/resultados/ de volta
make demo SCENARIO=x1
make demo-all                # os 13 cenários na ordem do vídeo (ou SCENARIOS="x3a x3b")
```

A lista de cenários e o que observar em cada um estão em `docs/cenarios/` e em `docs/roteiro-video.md`. Para ensaiar sem AWS: `make demo-sim SCENARIO=x1`.

Cenários intra (I1–I4) rodam na mesma frota de 8 nós: o runner passa ao `/reset` só os membros do cenário, e os nós do Oregon ficam de fora daquela execução.

## 5. Encerrar e retomar

| Situação | Comando | Efeito |
| --- | --- | --- |
| Pausa (fim da sessão do lab) | `make stop` | para as 8 instâncias; sem Elastic IP, nada é cobrado por endereço |
| Nova sessão do lab | renovar as credenciais (seção 2) e `make wake` | liga as instâncias, relê os IPs novos, refaz regras, inventário e lista de pares |
| Fim do trabalho | `make destroy` | apaga tudo o que o Terraform criou |

## 6. Problemas já vistos

| Sintoma | Causa | Solução |
| --- | --- | --- |
| `No valid credential sources found` no Terraform | perfil não encontrado ou com outro nome | `aws configure list-profiles`; ajustar `AWS_LAB_PROFILE` ou o cabeçalho em `~/.aws/credentials` |
| `The config profile (...) could not be found` | nome do perfil digitado errado | conferir com `grep -n '^\[' ~/.aws/credentials` (mostra só os cabeçalhos) |
| `Error when retrieving token from sso: Token has expired` no `aws` | o `~/.aws/config` tem uma sessão SSO com o mesmo nome do perfil | usar sempre os alvos do `make` (o `with-aws.sh` ignora o SSO) |
| `ExpiredToken` / `RequestExpired` | a sessão do lab acabou (~4 h) | Start Lab de novo, recolar o bloco (seção 2), `make wake` |
| `explicit deny ... policy/voc-cancel-cred` | credenciais de uma sessão do lab já encerrada (o lab as revoga) | recolar o bloco novo no perfil (seção 2); se exportou chaves à mão no shell, `unset AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN` |
| `make deploy` depois de uma pausa | as instâncias existem mas estão paradas, com IPs novos | usar `make wake`, que liga, relê os IPs e reconfigura |
| `pathspec 'v0.1.x' did not match any file(s) known to git` no passo "Clone the fixed tag" | a tag não foi enviada ao GitHub | `git tag v0.1.x && git push origin v0.1.x` e repetir; o `make check` já acusa isso antes do Ansible |
| `git push`: `RPC failed; HTTP 400` e `the remote end hung up unexpectedly` | o buffer HTTP padrão do git é pequeno para os resultados (PNGs e eventos, alguns MB) | `git config http.postBuffer 157286400` e repetir o push |
| `ansible-playbook: command not found` | Ansible não instalado | `brew install ansible` e repetir `make deploy` (o Terraform não recria nada) |
| Ansible falha em "Clock offset must stay under 5 ms" | NTP ainda sincronizando logo após o boot | esperar um minuto e repetir `make deploy` |
| `409` ao agendar | relógio do nó atrasado ou chamada lenta | o runner recusa disparar atrasado de propósito; repetir o cenário |

## Arquivos

| Caminho | Conteúdo |
| --- | --- |
| `terraform/main.tf` | provedores das duas regiões, regras de segurança entre os nós, inventário |
| `terraform/modules/region/` | 4 instâncias, chave e grupo de segurança de uma região |
| `ansible/site.yml`, `ansible/roles/node/` | configuração de cada réplica (Docker, NTP, código, `node.yaml`, systemd) |
| `ansible/panel.yml` | runner e painel em `va-a` |
| `ansible/topology.yml` | liga só os nós da Virgínia (`-e topology=intra`) ou todos; uso manual |
| `ansible/measure.yml` | mede a latência entre todos os pares |
| `ansible/failure.yml` | para ou liga o contêiner de um nó; uso manual (o X5 usa `POST /halt`) |
| `ansible/link.yml` | grava a injeção de atraso no `node.yaml`; uso manual (o runner a liga por execução) |
| `../scripts/with-aws.sh` | entrega as credenciais do lab a um comando, sem gravá-las |
