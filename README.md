# DeMech Pro v2.2 — Open Robotics Infrastructure on Solana

> **Website:** https://www.demech.net

DeMech connects **physical robots** to a **crypto-native coordination & payments layer** on **Solana**. Robots receive tasks, produce **verifiable telemetry** (Merkle roots), get **oracle attestations (ed25519)**, and are paid in **SPL tokens** from per-task **escrow vaults**.

---

## Why DeMech?

1. **Trust** — Verify robot outcomes without watching every second.  
   → Hash all telemetry into **Merkle trees** and sample proofs; **on-chain** attestations bind evidence to payouts.

2. **Payments** — Programmatic, auditable, instant payouts.  
   → Rewards are escrowed in **SPL token vaults** and released to robot ATAs when attested.

3. **Interoperability** — Heterogenous fleets, minimal glue code.  
   → **Edge Agent** ships a **ROS2 bridge** (Twist subscriber, Odometry publisher) and stable HTTP APIs.

---

## Architecture

```
+----------------+       HTTP        +------------------+      Tx + Ix (ed25519)     +--------------------+
|  Edge Agent    |  <--------------> |   Coordinator    |  -----------------------> |  Solana Program    |
|  (Robot side)  |                   |  (FastAPI)       |                           |  (Anchor, Rust)    |
|                |   submit root     |  store leaves    |   oracle signs msg        |  SPL escrow vault  |
| Telemetry ---> |   (Merkle)      ->|  serve proofs  ->|   add ed25519 verify ix ->|  pay to robot ATA  |
| ROS2 bridge    |                   |                  |                           |  state machine     |
+----------------+                   +------------------+                           +--------------------+
```

**Signed message**:  
`msg = task_pubkey (32) || telemetry_root (32) || spec_hash (32)` → **96 bytes**.  
On-chain, we **parse the ed25519 verify instruction** from the instructions sysvar and check pubkey + message. Replay protection via `attest_nonce` and `last_msg_hash`.

---

## Tech stack

- 🧭 **Solana** – https://solana.com  
- ⚓ **Anchor** – https://www.anchor-lang.com  
- 🦀 **Rust** – https://www.rust-lang.org  
- 💳 **SPL Token / ATAs** – https://spl.solana.com/token  
- 🐍 **Python 3.11** – https://www.python.org  
- 🚀 **FastAPI** – https://fastapi.tiangolo.com  
- 🤖 **ROS2 (rclpy)** – https://docs.ros.org  
- 🧪 **TypeScript** – https://www.typescriptlang.org  
- 🐳 **Docker Compose** – https://docs.docker.com/compose  
- ✅ **GitHub Actions** – https://docs.github.com/actions

---

## Repository layout

```
onchain/                      # Anchor workspace (Rust program)
  programs/demech/            # Program code (PDAs, escrow, attestation, ATA creation)
  tests/                      # TypeScript smoke/E2E scaffolding
coordinator/                  # FastAPI service (task mgmt, proof endpoint)
edge_agent/
  app/                        # Agent runtime (telemetry, merkle, ROS2 bridge, runner)
  config/agent.toml           # Agent config (uplink, ROS2 params)
tools/                        # Signer helpers (python+ts)
cli/                          # Minimal CLI to poke the coordinator
docker/                       # Dockerfiles + compose
.github/workflows/            # CI (default python-only + manual onchain)
```

---

## Installation guide

### 1) All-in-one (Docker)

```bash
docker compose -f docker/compose.local.yml up --build
# Services:
# - solana-localnet (8899)
# - coordinator (7000)
# - edge-simulator (2 robots)
# - web-dashboard (8080)
```

### 2) Install components separately

#### Coordinator (FastAPI)

```bash
cd coordinator
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m app.main  # http://localhost:7000
```

#### Edge Agent

```bash
cd edge_agent
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp config/agent.toml config/agent.local.toml
$EDITOR config/agent.local.toml
DEMECH_AGENT_CONFIG=config/agent.local.toml python -m app.main
```

- ROS2 support activates automatically when `rclpy` is importable and the config enables it.

#### On-chain (Anchor) — local

```bash
# install Solana + Anchor via official docs
solana --version
anchor --version

cd onchain
npm install
anchor build
anchor test
```

**Workspace safety** (required by Anchor):
```toml
# onchain/Cargo.toml (workspace root)
[workspace]
members = ["programs/demech"]
resolver = "2"

[profile.release]
overflow-checks = true
```

#### CLI

```bash
python -m cli.demech task create --reward 10 --deadline 900 --spec specs/inspection_area.json
python -m cli.demech task proof --task <TASK_ID> --index 0
```

---

## CI set-up

- `/.github/workflows/ci.yml` runs **always** on push/PR and only checks Python-side bits → **green and fast**.
- `/.github/workflows/onchain-manual.yml` runs **on-demand** in an Anchor container: build & test the program when needed.

If the container tag is not available, pin a different version inside `onchain-manual.yml`.

---

## Program details

- **Accounts (PDAs)**  
  - `Config`: oracle pubkey, token mint, fee bps  
  - `Robot`: owner, stake, reputation, status  
  - `Task`: creator, optional robot, reward, deadline, `spec_hash`, `telemetry_root`, `leaf_count`, vault bump, replay guards

- **Escrow & payout**  
  - Vault = PDA ATA seeded by `["vault", task_pubkey]`.  
  - `complete_task` creates robot ATA via Associated Token Program CPI if missing, then transfers reward.

- **Attestation**  
  - Oracle must sign the tx **and** include an ed25519 verify instruction for the 96-byte message.  
  - Program parses the instruction and validates it; then moves task to `attested`.

---

## Telemetry & Merkle proofs

- Edge Agent serializes telemetry frames deterministically, hashes leaves (`sha256`), builds a full Merkle tree, and submits:  
  - `root` (hex) + `leaf_hashes` (array of hex) to the coordinator.  
- Coordinator exposes `/proof?task=...&index=n` returning `{ leaf, siblings[], root }` to verify off-chain.

---

## Security considerations

- Use hardware-backed keys for the robot and the oracle in production.  
- Rate limits in the coordinator protect against flooding.  
- Replay protection enforced on-chain via `attest_nonce` and `last_msg_hash` (keccak).

---

## Troubleshooting

- **CI red?** The default pipeline is Python-only and should be green. Use the **manual on-chain** workflow for Anchor builds.  
- **Anchor build fails locally**: verify toolchain compatibility (Solana/Anchor versions), and ensure `[profile.release].overflow-checks = true` is present in the workspace Cargo.toml.

---

MIT © 2025 DeMech Contributors
