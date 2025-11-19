# DeMech Pro v2 — Open Robotics Infrastructure on Solana

DeMech Pro v2 is a production-grade scaffold that lets real robots participate in an on-chain economy:
they obtain identities, accept tasks, submit verifiable telemetry (Merkle roots), receive oracle attestations,
and get paid via SPL escrow transfers. This version adds:
- Real ed25519 signature verification wiring in the Solana program
- Proper SPL Associated Token Account (ATA) helpers
- Coordinator proof sampling endpoint returning leaf+Merkle siblings for a given index
- ROS2 bridge with real topics (Twist, Odometry) with graceful fallback when ROS2 is unavailable
- Git repo hygiene (.gitignore, .editorconfig, .gitattributes, CODEOWNERS, LICENSE)

## High-Level Architecture
- **On-Chain (Anchor, Rust):**
  - `Config` stores oracle authority and token mint
  - `Robot`, `Task` PDAs
  - SPL escrow vault per task (PDA)
  - ed25519 verification via instruction-sysvar parsing for an **ed25519 program** verification over message `(task_pubkey || telemetry_root || spec_hash)`
  - ATA helpers to ensure destination accounts exist
- **Edge Agent (Python, async):**
  - Collects telemetry frames, builds full SHA-256 Merkle tree
  - Reports root and leaf hashes to coordinator
  - Optional proof pull to self-check path verification
  - ROS2 publishers for `/cmd_vel` (geometry_msgs/Twist) and `/odom` (nav_msgs/Odometry) with no-op fallback
- **Coordinator (FastAPI):**
  - Task management
  - Accepts telemetry roots with an array of leaf hashes
  - Serves `/api/tasks/proof?task=<id>&index=<n>` returning `{leaf, index, siblings[]}`

## Security Model (Condensed)
- Edge signs telemetry frames → hashed into a root (privacy preserving). Only SHA-256 leaf hashes are sent to coordinator.
- On-chain, **oracle** must co-sign `submit_attestation`. We also require ed25519 program verification to be present in the transaction for the exact message.
- Task payout is released from the escrow vault PDA directly to the robot's ATA.

## Quickstart
```bash
docker compose -f docker/compose.local.yml up --build
```

CLI example (coordinator):
```bash
python -m cli.demech task create --reward 10 --deadline 900 --spec specs/inspection_area.json
```

Run Edge Agent (hardware or sim):
```bash
cd edge_agent
python -m app.main
```

## Merkle Proofs
- The edge agent sends leaf **hashes** to the coordinator along with the root.
- You can request a proof for a specific index:
```
GET /api/tasks/proof?task=<id>&index=<n>
→ { "leaf": "0x...", "index": n, "siblings": ["0x..", ...], "root":"0x..." }
```

## ed25519 Verification (On-Chain)
- We enforce `oracle` as a required signer in `submit_attestation`.
- Additionally, we parse the `Sysvar1: instructions` to ensure the transaction included **an ed25519 verification instruction** of the message `(task_pubkey || telemetry_root || spec_hash)`.
- This ensures the oracle not only signs the TX but also proves it signed that exact message.

> Note: This wiring is production-ready in structure but still a template. You will want to plug in your exact message format and robust parsing for ed25519 program instruction (multiple sigs, offsets, etc.).

## Repository Layout
```
onchain/           # Anchor program
edge_agent/        # Python async agent
coordinator/       # FastAPI oracle/matcher/proofs
cli/               # Typer CLI
web-dashboard/     # Minimal UI
docker/            # Compose and Dockerfiles
docs/              # Architecture and Ops
specs/             # Example task specs
```

## Roadmap
- Rate-limiting and per-robot quotas
- Encrypted telemetry leaf payloads
- Multi-oracle quorum
- ZK-enabled telemetry validation
