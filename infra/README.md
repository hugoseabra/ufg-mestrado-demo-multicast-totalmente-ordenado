# Infraestrutura na AWS (AWS Academy Learner Lab)

Oito instâncias EC2 `t3.micro`, uma réplica por máquina: quatro na Virgínia (`us-east-1`, nós 1–4, `va-a` a `va-d`) e quatro no Oregon (`us-west-2`, nós 5–8, `or-a` a `or-d`), uma por zona de disponibilidade. O Terraform cria as máquinas; o Ansible instala e configura cada réplica; o `make` junta tudo.

**Para rodar**, siga o passo a passo em [`docs/como-rodar.md`](../docs/como-rodar.md), caminho C: ferramentas, credenciais do lab, `make deploy`, cenários, `make stop`, e a tabela de problemas e soluções. O que cada comando `make` faz e onde ele age está na tabela [Todos os comandos `make`](../docs/como-rodar.md#todos-os-comandos-make). Este README explica como a infraestrutura funciona por dentro.

Todas as ferramentas (Terraform, Ansible, AWS CLI) rodam **no seu computador** e agem sobre as máquinas da AWS pela internet; ninguém precisa entrar nelas à mão.

## O que o `make deploy` faz

1. `make check`: confere as ferramentas, a chave SSH, as credenciais do lab e se a tag `REF` existe no GitHub.
2. `terraform apply`: cria 8 instâncias, 2 pares de chave, 2 grupos de segurança e 4 regras, e grava o inventário em `infra/ansible/inventory.yml`.
3. `site.yml`: espera o SSH, instala Docker e git, confere o NTP (diferença menor que 5 ms), clona a tag `REF`, gera a imagem e sobe o serviço `tom-node` em cada máquina.
4. `panel.yml`: instala o runner e o painel em `va-a`, de onde os cenários são disparados, e deixa a pasta de resultados gravável pelo usuário `ec2-user`. Para refazer só este passo: `make runner`.
5. `make health`: pergunta a cada nó se está no ar.

O `make wake` refaz os passos 2 a 5 depois de ligar as instâncias, porque sem Elastic IP os endereços mudam a cada vez que elas são ligadas.

## De onde vem a configuração de cada réplica (`node.yaml`)

Cada réplica lê, ao iniciar, o arquivo `/etc/tom/node.yaml` da sua própria máquina. Esse arquivo não está no repositório e ninguém o escreve à mão: ele é gerado em cadeia, a cada `make deploy`, `make wake` ou `make update`.

1. **Terraform** cria as máquinas e grava `infra/ansible/inventory.yml` no seu computador, com o número, a região, a zona e o IP de cada nó.
2. **Ansible** lê esse inventário e, para cada máquina, preenche o modelo [`ansible/roles/node/templates/node.yaml.j2`](ansible/roles/node/templates/node.yaml.j2) e grava o resultado em `/etc/tom/node.yaml` nela.
3. **A réplica** (contêiner Docker) recebe a pasta `/etc/tom` somente para leitura e carrega o arquivo ao subir.

O arquivo diz quem a réplica é (`node_id`, região, zona), em que portas escuta e quem são as outras (`peers`, o IP de cada uma). Como os IPs mudam quando as máquinas são religadas, o `make wake` gera tudo de novo.

No simulador não existe `node.yaml`: as réplicas são objetos dentro de um único programa. O teste de integração local, que sobe 4 réplicas de verdade no seu computador, cria arquivos temporários equivalentes, um por réplica ([`tests/integration/conftest.py`](../tests/integration/conftest.py)).

## Versão do código nas máquinas

O código nas máquinas é sempre o de uma **tag** do repositório público (`REF`, padrão no Makefile), nunca o da sua pasta local. Assim o que roda na AWS é o que foi testado.

Para trocar a versão numa frota já no ar: crie e envie a tag (`git tag v0.1.x && git push origin v0.1.x`) e rode `make update REF=v0.1.x`. Ele reclona, refaz a imagem, reinicia os nós e reinstala o runner em `va-a`.

## Rede

| Porta | Uso | Aberta para |
| --- | --- | --- |
| 7000 | protocolo entre as réplicas | só os 8 nós |
| 7100 | API de controle de cada nó | só `va-a`, onde rodam o runner e o painel |
| 22 | SSH | só o IP público do seu computador |

Cenários intra (I1 a I4) rodam na mesma frota de 8 nós: o runner passa ao `/reset` só os membros do cenário, e os nós do Oregon ficam de fora daquela execução.

## Credenciais

Quem entrega as chaves do lab aos comandos é [`scripts/with-aws.sh`](../scripts/with-aws.sh), chamado pelos alvos do `make`. Ele:

- lê o perfil `aws-lab-ufg` de `~/.aws/credentials` e exporta as três chaves só para o comando que está rodando; nada é gravado no repositório;
- dá prioridade ao perfil sobre chaves já exportadas no shell, que costumam ser de uma sessão do lab encerrada;
- desliga o `AWS_PROFILE`, para não usar uma sessão SSO com o mesmo nome no `~/.aws/config`;
- define `AWS_REGION=us-east-1` e libera o SSH apenas para o IP público da sua máquina (`TF_VAR_operator_cidr`).

A chave SSH é própria, criada no seu computador por `make keys` (`~/.ssh/tom-demo` e `~/.ssh/tom-demo.pub`), porque o `vockey` do lab só existe na Virgínia. O Terraform registra a parte pública nas duas regiões; a privada não sai do seu computador. O caminho vem da variável `SSH_KEY` do Makefile, que vale para o Terraform, o Ansible, o `ssh` e o `rsync`. Detalhes no passo C2 de [`docs/como-rodar.md`](../docs/como-rodar.md).

## Para quem publica uma versão nova

| Sintoma | Causa | Solução |
| --- | --- | --- |
| `pathspec 'v0.1.x' did not match any file(s) known to git` no passo "Clone the fixed tag" | a tag não foi enviada ao GitHub | `git tag v0.1.x && git push origin v0.1.x` e repetir; o `make check` já acusa isso antes do Ansible |
| `git push`: `RPC failed; HTTP 400` e `the remote end hung up unexpectedly` | o buffer HTTP padrão do git é pequeno para os resultados (PNGs e eventos, alguns MB) | `git config http.postBuffer 157286400` e repetir o push |

Os demais problemas de execução estão em [`docs/como-rodar.md`](../docs/como-rodar.md#problemas-e-soluções).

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
