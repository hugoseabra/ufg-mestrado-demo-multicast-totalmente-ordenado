# Multicast Totalmente Ordenado — Plano de Implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implementar em Python o multicast totalmente ordenado com relógios de Lamport (livro, §5.2), testado em simulação determinística e executado em 8 instâncias EC2 (Virgínia e Oregon), com os 13 cenários, relatórios, painel, documentação didática e roteiro de vídeo.

**Architecture:** Núcleo de protocolo puro e síncrono (entra pacote, saem pacotes e entregas) usado por dois ambientes: simulador de eventos discretos (testes) e runtime asyncio/TCP (AWS). Runner e painel ficam fora do protocolo e falam com os nós por uma API HTTP de controle. Terraform cria a frota; Ansible configura cada réplica.

**Tech Stack:** Python 3.12, stdlib no núcleo (`heapq`, `dataclasses`, `decimal`, `hashlib`), asyncio, FastAPI + uvicorn, httpx, PyYAML, Rich, Matplotlib, pytest, Docker, Terraform, Ansible.

**Spec:** `docs/superpowers/specs/2026-12-03-multicast-totalmente-ordenado-design.md` (design) sobre o PRD (https://claude.ai/artifact/XsFRHT9ScrQihsxxisrZaQ, rev 126). Onde o design não fala, vale o PRD. Executores leem os dois.

## Global Constraints

- Todo código em inglês: identificadores, arquivos, pastas, chaves de config e de cenário, campos de mensagem, eventos, logs, comentários, commits. Português só em `docs/`, roteiro e slides; rótulos do painel num único arquivo `src/tom/panel/labels.py`.
- Comentários citam seção e página do livro onde a regra aparece.
- Python 3.12; `src/tom/core/` e `src/tom/app/` importam só a biblioteca padrão.
- Grupo estático: 8 processos, ids inteiros 1–8 (va-a=1 … va-d=4, or-a=5 … or-d=8). Intra usa 1–4.
- Ordem total por `(ts, sender_id)` com ids inteiros (nunca string).
- Emissor não envia ACK da própria mensagem; entrega não incrementa o relógio; ACK pode chegar antes da mensagem.
- FIFO ligado também em `naive`.
- Saldo `Decimal` com 2 casas, `ROUND_HALF_UP`.
- Hash do log: SHA-256 da sequência de chaves entregues, cada uma serializada como `f"{ts}:{sender}"`, unidas por `,`.
- Nenhuma execução na AWS coloca duas réplicas na mesma instância. Rede simulada só em testes.
- Learner Lab: só `us-east-1` e `us-west-2`, `t3.micro`, Amazon Linux, sem IAM (usar `LabInstanceProfile`), `vockey` só em us-east-1. Sem Elastic IP.
- Nada de credencial no repositório. Instâncias clonam uma tag fixa do repositório público `hugoseabra/ufg-mestrado-demo-multicast-totalmente-ordenado`.
- Comandos: `make test`, `make deploy`, `make wake`, `make measure`, `make demo SCENARIO=<id>`, `make destroy`.

## Review Focus

1. **Par ainda não conectado na partida** (nó sobe antes dos outros): o transporte reconecta com backoff e não perde pacote — teste na Task 11.
2. **Hora agendada já no passado** (SSH lento, NTP defasado): o nó recusa com HTTP 409 em vez de disparar atrasado em silêncio — teste na Task 11.
3. **Estado sobrando entre execuções** (`naive` seguido de `tom`): o runner zera os 8 nós e confere relógio=inicial e fila vazia antes de cada execução — teste na Task 12.
4. **Pacote duplicado ou de emissor desconhecido** (reconexão TCP): é descartado com evento `DROPPED`, sem entregar duas vezes — teste na Task 4.
5. **Empate de timestamp com ids de dois dígitos ou ordem de ids invertida** (ex.: 2 e 10): desempate numérico — teste na Task 3.

---

## Estrutura de arquivos

```
pyproject.toml  Makefile  Dockerfile  README.md
src/tom/core/   clock.py packet.py fifo.py holdback.py events.py middleware.py
src/tom/app/    account.py mutex.py
src/tom/net/    shaper.py tcp.py
src/tom/sim/    network.py cluster.py
src/tom/node/   config.py server.py
src/tom/runner/ scenario.py invariants.py metrics.py sim_target.py aws_target.py cli.py
src/tom/report/ summary.py spacetime.py
src/tom/panel/  labels.py dashboard.py
scenarios/      i1.yaml i2.yaml i3.yaml i4.yaml x1.yaml x2.yaml x3a.yaml x3b.yaml x4.yaml x5.yaml x6.yaml e1.yaml e2.yaml
tests/          unit/ scenarios/ property/ integration/
infra/terraform/ main.tf variables.tf outputs.tf modules/region/
infra/ansible/  site.yml panel.yml topology.yml measure.yml failure.yml link.yml roles/node/
docs/           cenarios/<id>.md roteiro-video.md resultados/ superpowers/
```

---

## Fase 1 — Núcleo

### Task 1: Projeto, relógio de Lamport e pacote

**Files:**
- Create: `pyproject.toml`, `Makefile`, `src/tom/__init__.py`, `src/tom/core/clock.py`, `src/tom/core/packet.py`
- Test: `tests/unit/test_clock.py`, `tests/unit/test_packet.py`

**Interfaces:**
- Produces:
  - `class LamportClock(initial: int = 0)`: `.value: int`, `.tick_send() -> int` (C←C+1, retorna C), `.tick_receive(ts: int) -> int` (C←max(C,ts)+1).
  - `MsgKey = tuple[int, int]` (ts, sender).
  - `@dataclass(frozen=True) class Packet: sender: int; seq: int; ts: int; kind: Literal["MSG","ACK","ENTER","RELEASE"]; ref: MsgKey | None = None; payload: dict = {}` com `.key -> MsgKey` = `(ts, sender)`, `.to_json() -> str`, `Packet.from_json(s: str) -> Packet`.

- [ ] **Step 1: Write the failing tests**

```python
def test_send_increments():
    c = LamportClock(5); assert c.tick_send() == 6 and c.value == 6
def test_receive_takes_max_plus_one():
    c = LamportClock(8); assert c.tick_receive(8) == 9; assert c.tick_receive(6) == 10
def test_packet_roundtrip():
    p = Packet(sender=2, seq=0, ts=8, kind="ACK", ref=(6, 1))
    assert Packet.from_json(p.to_json()) == p and p.key == (8, 2)
```

- [ ] **Step 2:** `pytest tests/unit -v` → FAIL (import error)
- [ ] **Step 3:** Implementar `LamportClock` e `Packet` (§5.2, p. 262). `ref` serializa como lista e volta como tupla. `pyproject.toml` com pacote `tom` em `src/`, deps de runtime e extra `dev` (pytest). `Makefile` com `test: pytest -q`.
- [ ] **Step 4:** `make test` → PASS
- [ ] **Step 5:** `git commit -m "feat(core): lamport clock and packet"`

### Task 2: FifoBuffer

**Files:** Create `src/tom/core/fifo.py`; Test `tests/unit/test_fifo.py`

**Interfaces:**
- Consumes: `Packet`
- Produces: `class FifoBuffer(self_id: int, peers: list[int], enabled: bool = True)`: `.next_out_seq() -> int`; `.accept(p: Packet) -> tuple[list[Packet], bool]` → (pacotes liberados em ordem, `held` = True se `p` ficou retido). Desligado: devolve `[p]` direto. Pacote com `seq < next_expected` (duplicado) ou emissor fora de `peers` → `([], False)` e `.last_dropped = p`.

- [ ] **Step 1: Failing tests:** `test_in_order_passes`, `test_gap_holds_then_releases` (seq 1 chega antes de 0 → `([], True)`; depois 0 → `[p0, p1]`), `test_disabled_passes_out_of_order`, `test_duplicate_dropped` (seq 0 duas vezes → segunda devolve `[]` e `last_dropped`), `test_unknown_sender_dropped`.
- [ ] **Step 2:** rodar → FAIL
- [ ] **Step 3:** `next_expected: dict[int,int]` + `held: dict[int, dict[int, Packet]]` (RF-03).
- [ ] **Step 4:** rodar → PASS
- [ ] **Step 5:** commit `feat(core): per-sender fifo buffer`

### Task 3: HoldBackQueue

**Files:** Create `src/tom/core/holdback.py`; Test `tests/unit/test_holdback.py`

**Interfaces:**
- Produces: `class HoldBackQueue(others_of: Callable[[int], set[int]])`: `.add(p: Packet)`; `.ack(key: MsgKey, by: int)` (guarda mesmo sem a mensagem); `.head() -> Packet | None` (menor `(ts, sender)`); `.acked_by(key) -> set[int]`; `.pop_head() -> Packet` (remove mensagem e seus ACKs); `.snapshot() -> list[dict]` (`key`, `missing_acks` em ordem) para o painel; `__len__`.

- [ ] **Step 1: Failing tests:** `test_orders_by_ts_then_id`; `test_tie_numeric_id` (mesmo ts, senders 10 e 2 → head é sender 2); `test_ack_before_message_kept` (ack de (6,1) por 2, depois add m1 → `acked_by((6,1)) == {2}`); `test_pop_clears_acks`.
- [ ] **Step 2:** FAIL
- [ ] **Step 3:** `heapq` de `(ts, sender, Packet)` + `dict[MsgKey, set[int]]` (RF-04/05).
- [ ] **Step 4:** PASS
- [ ] **Step 5:** commit `feat(core): hold-back queue`

### Task 4: Middleware (naive e tom) e eventos

**Files:** Create `src/tom/core/events.py`, `src/tom/core/middleware.py`; Test `tests/unit/test_middleware.py`, `tests/unit/test_slide14.py`

**Interfaces:**
- Consumes: Tasks 1–3.
- Produces:
  - `@dataclass class Event: kind: Literal["SEND","RECV","FIFO_HELD","QUEUED","DELIVERED","DROPPED","CS_ENTER","CS_EXIT"]; node: int; clock: int; key: MsgKey | None; packet_kind: str | None; wall: float`.
  - `@dataclass class Output: send: list[Packet]; deliver: list[Packet]; events: list[Event]` (cada pacote de `send` vai para todos os outros membros).
  - `class Middleware(node_id: int, members: list[int], mode: Literal["naive","tom"], fifo: bool = True, initial_clock: int = 0, implicit_ack: bool = False, wall: Callable[[], float] = time.time)`: `.multicast(payload: dict, kind="MSG") -> Output`; `.receive(p: Packet, will_multicast: bool = False) -> Output`; `.reset()`; propriedades `.clock`, `.arrivals: list[MsgKey]`, `.log: list[MsgKey]`, `.queue` (HoldBackQueue).
- Regras: `multicast` → `tick_send`, carimba seq, põe na própria fila (tom) ou entrega direto (naive). `receive` → FIFO; para cada pacote liberado: `tick_receive`; MSG em tom → fila + envia ACK (`tick_send`, `ref=key`); ACK → `queue.ack`. Depois aplica regra de entrega em laço (RF-06). Em naive: MSG entrega ao receber, sem ACK. `arrivals` registra só MSG.

- [ ] **Step 1: Failing test do slide 14** (valores exatos do PRD §4)

```python
def test_slide14_values():
    # initial C1=5 C2=4 C3=8 C4=7; P1 sends m1
    # P2: recv m1, send ack -> 7, 8
    # P3: recv Ack(P2), recv m1, send ack -> 9, 10, 11
    # P4: recv Ack(P2), recv Ack(P3), recv m1, send ack -> 9, 12, 13, 14
    ...
    assert m1.ts == 6 and ack2.ts == 8 and ack3.ts == 11 and ack4.ts == 14
    assert clocks_after_each_event[3] == [9, 10, 11] and clocks_after_each_event[4] == [9, 12, 13, 14]
    assert all(n.queue.snapshot() == nodes[1].queue.snapshot() for n in nodes.values())  # antes da entrega
```

  Outros testes: `test_sender_sends_no_self_ack` (4 nós → um multicast gera 3 ACKs); `test_delivers_only_when_all_others_acked`; `test_delivery_does_not_tick`; `test_naive_delivers_on_receive_no_ack`; `test_duplicate_packet_not_delivered_twice` (mesmo pacote recebido duas vezes → um `DELIVERED`, um `DROPPED`).
- [ ] **Step 2:** FAIL
- [ ] **Step 3:** Implementar conforme as regras acima (§5.2, p. 263–264). `implicit_ack` fica para a Task 8: aqui o parâmetro existe e é ignorado.
- [ ] **Step 4:** PASS
- [ ] **Step 5:** commit `feat(core): middleware with naive and total-order modes`

### Task 5: Conta replicada

**Files:** Create `src/tom/app/account.py`; Test `tests/unit/test_account.py`

**Interfaces:**
- Produces: `class Account(initial: Decimal = Decimal("1000.00"))`: `.apply(p: Packet)` (payload `{"op":"deposit","amount":"100"}` ou `{"op":"interest","percent":"1"}`); `.balance: Decimal`; `.log: list[MsgKey]`; `.log_hash() -> str`.

- [ ] **Step 1:** `test_fig59_orders` (deposit→interest = `1111.00`; interest→deposit = `1110.00`); `test_rounding_half_up` (`1000.005` com 0% → `1000.01`); `test_log_hash_format` (hash de `[(6,1),(9,2)]` = sha256 de `"6:1,9:2"`).
- [ ] **Step 2:** FAIL → **Step 3:** implementar (RF-08) → **Step 4:** PASS
- [ ] **Step 5:** commit `feat(app): replicated account`

## Fase 2 — Cenários em simulação

### Task 6: Rede simulada, modelador de enlace e cluster

**Files:** Create `src/tom/net/shaper.py`, `src/tom/sim/network.py`, `src/tom/sim/cluster.py`; Test `tests/unit/test_sim.py`

**Interfaces:**
- Produces:
  - `class LinkShaper(seed: int, base_ms: dict[tuple[int,int], float], jitter_ms: float = 0.0, reorder: bool = False, overrides: dict[tuple[int,int], float] = {})`: `.delay(src, dst) -> float` (ms). `reorder=True` sorteia atraso extra por pacote (até 3× a base), quebrando a ordem dentro do enlace.
  - `class SimNetwork(shaper: LinkShaper)`: fila de eventos com tempo virtual em ms; `.schedule(at_ms, fn)`, `.send(src, dst, packet)`, `.run_until_idle()`, `.now_ms`.
  - `class SimCluster(members: list[int], mode, fifo, initial_clocks: dict[int,int], implicit_ack, app: Literal["account","mutex"], shaper)`: `.op(at_ms: float, node: int, payload: dict)`; `.stop(at_ms, node)`; `.run() -> RunResult`.
  - `@dataclass class NodeResult: node: int; arrivals: list[MsgKey]; log: list[MsgKey]; balance: Decimal | None; log_hash: str; events: list[Event]; max_queue: int; fifo_held: int` e `@dataclass class RunResult: nodes: dict[int, NodeResult]; packets: int; mode: str` (em `src/tom/runner/metrics.py`, criado aqui).
- Matrizes de latência de ida (PRD §7): intra 1 ms entre 1–4; inter 1 ms dentro da região, 35 ms entre regiões. Constantes `INTRA_MS`, `INTER_MS` em `shaper.py`, substituíveis pela matriz medida (Task 17).

- [ ] **Step 1:** `test_same_seed_same_result`; `test_inter_latency` (pacote 1→5 chega em 35 ms); `test_reorder_breaks_link_order` (com `reorder=True` e semente fixa, dois pacotes 1→5 chegam invertidos); `test_stopped_node_neither_sends_nor_receives`.
- [ ] **Step 2:** FAIL → **Step 3:** implementar; o nó parado descarta tudo a partir de `at_ms` → **Step 4:** PASS
- [ ] **Step 5:** commit `feat(sim): deterministic network and cluster`

### Task 7: Formato YAML, invariantes, métricas e catálogo I1–X6

**Files:** Create `src/tom/runner/scenario.py`, `src/tom/runner/invariants.py`, `src/tom/runner/sim_target.py`, `scenarios/{i1,i2,i3,i4,x1,x2,x3a,x3b,x4,x5,x6}.yaml`; Modify `src/tom/runner/metrics.py`; Test `tests/scenarios/test_catalog.py`, `tests/unit/test_invariants.py`

**Interfaces:**
- Produces:
  - `load_scenario(path) -> Scenario` com campos: `id: str; title: str; topology: Literal["intra","inter","four"]; modes: list[str]; fifo: bool = True; implicit_ack: list[bool] = [False]; app: str = "account"; initial_clocks: dict[int,int] = {}; ops: list[Op(at_ms, node, payload)]; network: NetSpec(jitter_ms, reorder, seed, overrides) | None; aws_injection: bool; failures: list[Failure(at_ms, node)]; expect: dict`.
  - Invariantes (PRD §8), cada um `(result: RunResult) -> list[str]` (lista de violações): `total_order`, `validity`, `integrity`, `fifo_per_sender`, `ts_order`, `convergence`, `prefix_consistency`, `mutex_safety`, `mutex_order`. `check_tom(result)` roda os seis primeiros.
  - `run_sim(scenario, mode, implicit_ack=False) -> RunResult` em `sim_target.py`.
  - Métricas em `metrics.py`: `delivery_latency_ms(result, node) -> tuple[p50, p99]` (envio→entrega no próprio emissor), `packets_per_multicast(result) -> float`, `divergence(results: list[RunResult]) -> float`, `arrivals_differ(result) -> bool`.
- Chaves de `expect` aceitas: `converge`, `naive_diverges`, `first_delivered_sender`, `timestamps` (lista), `self_latency_ms_approx`, `neighbor_latency_ms_approx`, `blocked_after_failure`, `arrival_order_differs`, `order_violation_with_seed`.

- [ ] **Step 1:** Testes de invariante com `RunResult` montados à mão (um violando cada invariante). `test_catalog.py` parametrizado por arquivo e modo, com estes resultados esperados (PRD §7):
  - I1 tom converge; I2 naive diverge em pelo menos uma semente das 10 primeiras, tom converge
  - I3 menor id entregue primeiro em todas
  - I4 timestamps `[6, 8, 11, 14]`; variante com m2 concorrente segue a proposta do slide 15 (PRD §15)
  - X1 naive termina `1111.00` na Virgínia e `1110.00` no Oregon; tom converge
  - X2 vizinho a 1 ms entrega em ~70 ms (±5)
  - X3a quebra `total_order` na semente fixa; X3b passa os seis invariantes com `fifo_held > 0`
  - X4 enlace a 800 ms deixa a entrega mais lenta em todos
  - X5 nada é entregue após a falha e `prefix_consistency` vale
  - X6: chegada na Virgínia tem m1 antes de m3, no Oregon m3 antes de m1; entrega igual nas oito com m1<m2 e m3<m4
- [ ] **Step 2:** FAIL
- [ ] **Step 3:** Implementar loader, invariantes, `run_sim` e os 11 YAMLs. Procurar por varredura a semente do X3a e fixá-la no YAML.
- [ ] **Step 4:** `make test` → PASS
- [ ] **Step 5:** commit `feat(runner): scenario format, invariants and catalog`

### Task 8: ACK implícito (E1)

**Files:** Modify `src/tom/core/middleware.py`; Create `scenarios/e1.yaml`; Test `tests/unit/test_implicit_ack.py`, caso E1 em `tests/scenarios/test_catalog.py`

**Interfaces:** com `implicit_ack=True`, a cabeça sai quando, de cada outro processo, chegou ACK **ou** qualquer pacote com `ts` maior que o da cabeça (slide 13; exercício da p. 264). Com `receive(p, will_multicast=True)`, o nó não envia o ACK. `SimCluster` passa `will_multicast=True` quando o nó tem operação agendada para os próximos 1 ms.

- [ ] **Step 1:** `test_higher_ts_message_counts_as_ack`; `test_no_ack_when_will_multicast`; E1: a rajada do I2 com a opção desligada e ligada → `log` idêntico e `packets` menor com a opção ligada.
- [ ] **Step 2:** FAIL → **Step 3:** implementar → **Step 4:** PASS
- [ ] **Step 5:** commit `feat(core): implicit ack option`

### Task 9: Exclusão mútua (E2)

**Files:** Create `src/tom/app/mutex.py`; Create `scenarios/e2.yaml`; Test `tests/unit/test_mutex.py`, caso E2 no catálogo

**Interfaces:**
- Produces: `class Mutex(node_id, members, coordinated: bool, initial_clock=0)`: `.request() -> Output`; `.receive(p) -> Output`; `.release() -> Output`; `.in_cs: bool`; eventos `CS_ENTER`/`CS_EXIT`. Coordenado = Fig. 5.10 (p. 265–266): ENTER na própria fila e a todos; quem recebe guarda e responde ACK sempre; entra quando o próprio ENTER é a cabeça e já chegou uma mensagem de cada outro; ao sair, limpa ACKs e envia RELEASE. Não coordenado (decisão do design): entra assim que pede. Tempo na região crítica: 50 ms simulados.
- Usa `LamportClock` e `HoldBackQueue`, sem `Middleware`.

- [ ] **Step 1:** `test_one_at_a_time_in_ts_order` (8 nós pedem juntos); `test_message_count` (21 por entrada e saída com 8 nós); `test_uncoordinated_overlaps` (`mutex_safety` acusa violação); `test_stale_ack_cleared` (ACK atrasado não trava a cabeça, p. 266).
- [ ] **Step 2:** FAIL → **Step 3:** implementar → **Step 4:** PASS
- [ ] **Step 5:** commit `feat(app): mutual exclusion with total order`

### Task 10: Testes de propriedade e controle negativo

**Files:** Test `tests/property/test_invariants_hold.py`, `tests/property/test_negative_controls.py`

- [ ] **Step 1:** Propriedade: 200 sementes (`random.Random(seed)`); de 3 a 8 nós; até 50 operações por nó; jitter e `reorder` aleatórios com FIFO ligado → `check_tom` sem violações. Controle negativo: naive diverge na inter (X1, 20 sementes, divergência > 0); FIFO desligado quebra a ordem na semente do X3a.
- [ ] **Step 2:** rodar; corrigir o núcleo se algo falhar
- [ ] **Step 3:** marcar a propriedade com `@pytest.mark.slow` e incluí-la em `make test` (tempo-alvo < 60 s)
- [ ] **Step 4:** commit `test: property and negative-control suites`

## Fase 3 — Nó real e frota mínima

### Task 11: Transporte TCP, processo do nó, API de controle e imagem

**Files:** Create `src/tom/net/tcp.py`, `src/tom/node/config.py`, `src/tom/node/server.py`, `Dockerfile`; Test `tests/integration/test_node_local.py`

**Interfaces:**
- Produces:
  - `NodeConfig` (YAML em `/etc/tom/node.yaml`): `node_id, region, zone, protocol_port=7000, control_port=7100, peers: dict[int, str]` (id→host), `mode, fifo, implicit_ack, initial_clock, app, shaper: {enabled, seed, jitter_ms, reorder, overrides}`.
  - `class TcpTransport(cfg, on_packet: Callable[[Packet], None])`: uma conexão persistente por par ordenado (o nó i abre para j), JSON por linha; `.start()`, `.send_all(p)`; reconecta com backoff de 0,1 a 2 s e enfileira os pacotes até conectar. O `LinkShaper` (se ligado) atrasa cada envio com `asyncio.sleep`.
  - API FastAPI na `control_port`: `POST /schedule {"at_wall": float, "payload": {...}}` → 202, ou 409 se `at_wall < now + 0.05`; `GET /state` → `{node, clock, balance, queue, log_hash, arrivals, log, mode}`; `GET /events?since=<int>` → lista de `Event`; `POST /reset {mode, fifo, implicit_ack, initial_clock, app, shaper}` → zera tudo; `POST /mutex/request`; `GET /health`.
  - `python -m tom.node.server --config <path>`; o Dockerfile roda esse comando com `--network host`.
- [ ] **Step 1:** Teste com 4 processos em localhost, portas distintas (permitido só em teste): I1 agendado via `/schedule` converge; `test_peer_starts_late` (o nó 4 sobe 2 s depois e nenhum pacote se perde); `test_schedule_in_past_rejected` (409).
- [ ] **Step 2:** FAIL → **Step 3:** implementar; o laço asyncio chama `Middleware` e aplica `Output` → **Step 4:** PASS
- [ ] **Step 5:** commit `feat(node): tcp transport, node process and control api`

### Task 12: Alvo AWS do runner e CLI

**Files:** Create `src/tom/runner/aws_target.py`, `src/tom/runner/cli.py`; Test `tests/integration/test_aws_target_local.py`

**Interfaces:**
- Produces: `run_remote(scenario, mode, inventory: dict[int,str], implicit_ack=False) -> RunResult`. Sequência: `POST /reset` em todos (com shaper se `aws_injection`) → `GET /state` confere relógio=inicial e fila vazia (falha antes de começar se algum nó não zerou) → agenda cada op para `t0 = now + 2 s + at_ms` → espera ficar ocioso (5 s sem eventos, ou um teto por cenário) → coleta `/state` e `/events`. Falhas do X5 chamam `ansible-playbook failure.yml` no instante agendado.
  - Regra de desordem (design §7): para cenários com `expect.arrival_order_differs`, repete a execução naive até 5 vezes; se não houver desordem, avisa e roda com injeção. O I1 fica fora dessa regra.
  - CLI: `python -m tom.runner.cli demo <id> --target {sim,aws} [--inventory infra/ansible/inventory.yml] [--panel] [--record]` roda naive e depois tom (ou só os modos do YAML) e grava os resultados (Task 13).
- [ ] **Step 1:** Contra os 4 nós locais da Task 11: `test_reset_verified_before_run` (um nó com estado sujo e reset falho → erro antes de agendar); `test_naive_then_tom_independent`.
- [ ] **Step 2:** FAIL → **Step 3:** implementar → **Step 4:** PASS
- [ ] **Step 5:** commit `feat(runner): remote target and cli`

### Task 13: Relatório e diagrama espaço-tempo

**Files:** Create `src/tom/report/summary.py`, `src/tom/report/spacetime.py`; Test `tests/unit/test_report.py`

**Interfaces:**
- Produces: `write_run(result, scenario, out_dir: Path)` grava `events.jsonl`, `summary.txt` (convergência, p50 e p99 da latência, pacotes por multicast, fila máxima, `FIFO_HELD`) e `spacetime.png`. O diretório é `docs/resultados/<id>/<YYYYmmdd-HHMMSS>-<mode>/`.
  - `draw_spacetime(result, path, title)`: uma linha por réplica no estilo do slide 14, setas de envio a recebimento e o relógio anotado em cada evento. Regra de desenho: o recebimento nunca fica acima do envio; ajusta a posição para envio + ε quando a hora de parede indicar o contrário (PRD §9).
- [ ] **Step 1:** `test_summary_fields`; `test_receive_never_drawn_before_send` (eventos com relógio de parede invertido → coordenadas corrigidas); `test_png_written`.
- [ ] **Step 2:** FAIL → **Step 3:** implementar com Matplotlib (backend Agg) → **Step 4:** PASS
- [ ] **Step 5:** commit `feat(report): run summary and space-time diagram`

### Task 14: Painel de terminal

**Files:** Create `src/tom/panel/labels.py`, `src/tom/panel/dashboard.py`; Test `tests/unit/test_panel.py`

**Interfaces:**
- Produces: `render(states: dict[int, dict], verdict: str | None, compact: bool) -> rich.console.RenderableType`. É uma coluna por réplica: nome, região e relógio; depois chegada, fila com os ACKs faltantes, retidos FIFO, entrega e saldo. O rodapé traz o veredito ("convergiram" / "divergiram"). `render_side_by_side(naive: RunResult, tom: RunResult)` mostra os dois blocos paralelos. `live(inventory, interval=0.2)` lê `/state`, e `replay(events_path)` relê uma execução gravada. `--record` = modo gravação: `compact=True` com 8 nós e sem bordas extras. Todo texto visível vem de `labels.py`, em português.
- [ ] **Step 1:** Renderizar com `Console(record=True, width=200)` e conferir o texto exportado: 8 colunas cabem em 200 com `compact`; aparece "divergiram" quando os hashes diferem; o lado a lado mostra os saldos `1111.00` e `1110.00`.
- [ ] **Step 2:** FAIL → **Step 3:** implementar → **Step 4:** PASS
- [ ] **Step 5:** commit `feat(panel): live, side-by-side and replay terminal panel`

### Task 15: Terraform (duas regiões)

**Files:** Create `infra/terraform/{main.tf,variables.tf,outputs.tf}`, `infra/terraform/modules/region/{main.tf,variables.tf,outputs.tf}`

**Interfaces:**
- Produces: um módulo por região com 4 `aws_instance` `t3.micro`, AMI Amazon Linux 2023 (via `data aws_ami`), uma por zona a/b/c/d e `iam_instance_profile = "LabInstanceProfile"`. Inclui `aws_key_pair` importando a mesma chave pública em cada região (`var.public_key_path`) e um security group com 7000 aberta só para os IPs dos 8 nós, 7100 só para va-a e 22 só para `var.operator_cidr`. Sem EIP e sem IAM. A variável `var.topology` não destrói nada: os 8 sempre existem. O output `inventory` é renderizado num `local_file` em `infra/ansible/inventory.yml` com `ansible_host`, `node_id`, `region`, `zone` e `instance_id`.
- Regras de SG entre regiões: usar o CIDR `/32` do IP público de cada nó; como o IP muda ao religar, o `make wake` reaplica (`terraform apply -refresh-only` + `apply`).
- [ ] **Step 1:** `terraform -chdir=infra/terraform init && terraform validate` → sucesso
- [ ] **Step 2:** `terraform plan` com credenciais do lab (Hugo exporta a cada sessão) → 8 instâncias, 0 EIP, 0 recurso de IAM
- [ ] **Step 3:** commit `feat(infra): terraform fleet for us-east-1 and us-west-2`

### Task 16: Ansible e alvos do Makefile

**Files:** Create `infra/ansible/{ansible.cfg,site.yml,panel.yml,topology.yml,measure.yml,failure.yml,link.yml}`, `infra/ansible/roles/node/{tasks,templates,handlers}/…`; Modify `Makefile`

**Interfaces:**
- `site.yml`: instala Docker, clona a tag `var.repo_ref` do repositório público, faz o build da imagem e grava `/etc/tom/node.yaml` a partir de `host_vars` (id, região, zona) e da lista de pares. Sobe uma unidade systemd `tom-node` (contêiner com `--network host`, `restart=always`, ativa no boot).
- `panel.yml`: instala o pacote `tom` com o extra `panel` em va-a.
- `topology.yml -e topology=intra|inter`: regrava os pares e reinicia; os nós de fora ficam parados.
- `measure.yml`: roda `python -m tom.net.probe` (50 pings TCP por par, p50) e traz a matriz em `docs/resultados/latency-matrix.json`. Cria `src/tom/net/probe.py` com um teste unitário de formato.
- `failure.yml -e node=or-b -e action=stop|start` e `link.yml -e enabled=true -e seed=… -e overrides=…`.
- Makefile: `deploy` (terraform apply + site + panel), `wake` (inicia as instâncias paradas, refresh, regrava o inventário e reaplica site e topology, depois `GET /health` em todos), `measure`, `demo SCENARIO=x` (via SSH em va-a: `python -m tom.runner.cli demo $(SCENARIO) --target aws --panel`, e traz `docs/resultados/` com rsync), `stop` (para as instâncias), `destroy`.
- [ ] **Step 1:** `ansible-playbook --syntax-check` em todos; `ansible-lint` sem erros
- [ ] **Step 2:** Com a frota mínima (só os 4 da Virgínia, `-e topology=intra`): `make deploy && make demo SCENARIO=i1` → painel com 4 colunas e veredito "convergiram" em tom. **Critério de pronto da Fase 3.**
- [ ] **Step 3:** commit `feat(infra): ansible roles, playbooks and make targets`

## Fase 4 — Frota completa e resultados

### Task 17: Execução dos 13 cenários na AWS

**Files:** Create `docs/resultados/README.md`, `docs/resultados/tabela-intra-inter.md`; Modify `src/tom/net/shaper.py` (aceita `latency-matrix.json`)

- [ ] **Step 1:** `make deploy` (8 nós), `make measure`; carregar a matriz medida no simulador e rodar `make test` de novo (as expectativas de latência do X2 passam a usar a matriz)
- [ ] **Step 2:** `make demo SCENARIO=<id>` para os 13 cenários. I4, X3a, X3b e X4 rodam com `aws_injection`; o I4 usa atrasos de centenas de ms por enlace (design §7). Conferir os invariantes em cada execução tom (o CLI imprime as violações)
- [ ] **Step 3:** Gerar `tabela-intra-inter.md`: divergência naive (N=20), latência p50/p99, pacotes por multicast (esperado 12 com 4 nós e 56 com 8), fila máxima e `FIFO_HELD`, todos medidos na AWS
- [ ] **Step 4:** `make stop`; commit `docs: aws results for all scenarios`

## Fase 5 — Documentação, roteiro e slides

### Task 18: README, docs por cenário e roteiro do vídeo

**Files:** Create `README.md`, `docs/cenarios/{i1,…,e2}.md` (13 arquivos), `docs/roteiro-video.md`

- [ ] **Step 1:** README em português: problema, algoritmo (com referência ao livro), camadas → pastas, como rodar os testes, como implantar e a lista de cenários com links.
- [ ] **Step 2:** Um doc por cenário com uma tabela no estilo do PRD:

| Campo | Conteúdo |
| --- | --- |
| Objetivo | o que o cenário prova |
| Mecanismo comprovado | requisito RF-xx |
| Topologia e injeção | intra, inter ou com injeção |
| Resultado esperado | o resultado definido para o cenário |
| Resultado medido | link para `docs/resultados/<id>/…` |
| Livro | seção e página |

- [ ] **Step 3:** `roteiro-video.md`: um bloco por cenário, na ordem do PRD §13. Primeiro I1, X1 naive, X1 tom, I4, X2 e X5; depois X6, X3a, X3b, I2, I3 e X4; por fim E1 e E2. Cada bloco traz: (1) o comando exato, (2) o que observar na tela (coluna e número), (3) uma narração de 2 a 4 frases, (4) a referência do livro. Abre com o "antes de gravar" (`make wake`, `topology`) e fecha com o `make stop`.
- [ ] **Step 4:** Conferir que cada número citado nos docs vem de `docs/resultados/`; commit `docs: readme, per-scenario docs and video script`

### Task 19: Slides de 20 minutos (PDF)

- [ ] **Step 1:** Deck no tipo Slides com 12 a 15 slides e diagramas como foco. Roteiro: problema (Fig. 5.9), premissas, relógio de Lamport, algoritmo e slide 14 resolvido com o PNG real, por que funciona, cinco mecanismos, arquitetura em camadas (Fig. 5.8), implantação nas duas regiões, resultados (tabela intra × inter e diagramas), extras E1 e E2, limitações e como seriam resolvidas (tabela do PRD §3), links para o repositório e o vídeo. Cada conceito leva a referência do livro.
- [ ] **Step 2:** Exportar em PDF e conferir: nenhum número fora de `docs/resultados/`, tempo de fala de ~20 min (cerca de 1,5 min por slide).
