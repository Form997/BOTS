# HAI ĐẤT DOTS

![Primary Language: DCL 3.0 (.dcog)](https://img.shields.io/badge/Language-DCL%203.0%20(.dcog)-00B8A9?style=flat-square)
![Bytecode: DCLB/3.0](https://img.shields.io/badge/Bytecode-DCLB%2F3.0%20%7C%20DCLM%2F0.1-2B5B84?style=flat-square)
![VM: DCVM/3.0 + dcvm-rs 3.0.0](https://img.shields.io/badge/VM-DCVM%2F3.0%20%2B%20dcvm--rs%203.0.0-DEA584?style=flat-square)
![Release: v3.0.0](https://img.shields.io/badge/Release-v3.0.0%20(Dev%2FEdge)-2EA44F?style=flat-square)

**Official monorepository for the complete HAI ĐẤT DOTS system.**

> **Language architecture note:** HAI ĐẤT DOTS cognitive and governance modules (**27 pure `.dcog` modules** in `dots.dcog.json`) are authored in **DCL 3.0 (`.dcog`)** — an original cognitive programming language (`plan`, `revoke`, `reflect`, `agent`, `delegate`, `dispute`, `recall`) compiled to sealed `.dcb` (`DCLB/3.0`) bytecode and `.dcogm` (`DCLM/0.1`) mesh bundles. Python (`DCL/dcl_lang/`) serves as the zero-dependency Stage-0 bootstrap compiler/VM (`DCVM/3.0`), and Rust (`DCL/dcvm-rs/`) provides the zero-dependency Stage-1 native compiler/verifier/VM (`dcvm-rs 3.0.0`). TextMate grammar for `.dcog` is located at `DCL/syntax/dcl.tmLanguage.json`.
>
> - **Giáo trình ngôn ngữ DCL V3 (Chương 1 → 5):** [`DOCUMENTATION/DCL_TEXTBOOK/README.md`](DOCUMENTATION/DCL_TEXTBOOK/README.md)
> - **Báo cáo kiểm chuẩn 6 trụ cột DCL:** [`DOCUMENTATION/DCL_6_PILLARS_CONFORMANCE.md`](DOCUMENTATION/DCL_6_PILLARS_CONFORMANCE.md)
> - **Quy tắc ưu tiên DCL (DCL-First):** [`DOCUMENTATION/DCL_FIRST_RULE.md`](DOCUMENTATION/DCL_FIRST_RULE.md)
> - **Hồ sơ phát hành V3 (`3.0.0-rc1`):** [`DOCUMENTATION/RELEASE_CANDIDATE_3.0.0-rc1.md`](DOCUMENTATION/RELEASE_CANDIDATE_3.0.0-rc1.md)

- Repository: https://github.com/Form997/BOTS
- Project owner: HAI ĐẤT
- Architecture baseline: Master Architecture 0.1 + DCL V3 (`3.0.0`)
- Repository model: Monorepo — one source of truth for all DOTS modules
- Current stage: **V3 (`v3.0.0`, Manager-approved for Development / Local-First Edge)** — 79/79 executable tests PASS locally on Python 3.11.9; Stage-1 Rust `dcvm-rs 3.0.0` cross-verified in GitHub Actions CI; production remains gated on `ODR-001/004/005/006/007`.

## Quickstart (Local-First Edge)

```bash
# 1. Run automated security & SBOM release gate (27 .dcog modules)
python SECURITY/release_gate.py

# 2. Run full test suite (79 tests) & reproducible benchmark
python -m unittest discover -s TESTS -v
python TESTS/dcl_benchmark.py

# 3. Run the headless Sun lifecycle prototype (no 3D or video)
python -m DCL.life compile DCL/life/examples/sun.dclife -o sun.dcll
python -m DCL.life run sun.dcll DCL/life/examples/day.json -o sun-trace.json
```

## Mission

HAI ĐẤT DOTS is a governed, modular AI system designed to perceive signals, reason over evidence, manage long-term memory, propose goals, conduct bounded research and improvement in a sandbox, and operate approved digital or physical interfaces under explicit permissions.

DOTS must distinguish verified knowledge, observations, inferences, hypotheses, disputed claims and superseded information. Computational affect may influence attention and prioritization; it must never determine factual truth.

### Sun · nghiên cứu thực thể số

Hai nền tảng thử nghiệm độc lập, không 3D/video:

- [DCL-Life 0.1](DCL/life/README.md): quy luật duy trì trạng thái, giới hạn nguồn lực, phục hồi và dừng.
- [DCL-Mission 0.1](ARCHITECTURE/DCL_MISSION_SPEC_0.1.md): mốc Sun 0.2, đề xuất và chạy nhiệm vụ quan sát trong phạm vi local được người vận hành cho phép, có ngân sách và tiêu chí chấp nhận.
- Hướng tiếp: cảm nhận có nguồn, suy luận DCL 3.0, kho nhớ và kiểm chứng, đề xuất mục tiêu, thử nghiệm có kiểm soát. Chưa có quyền truy cập bên ngoài, chưa tích hợp nhận thức DCL 3, chưa chứng minh sự sống sinh học, ý thức, hoặc năng lực vượt Agent.

Chỉ triển khai từng mốc sau kiểm thử và Manager duyệt; không thay thế DCL 3.0 hay các cổng bảo mật hiện hành. Mã giao diện cũ được giữ nguyên làm lịch sử, không dùng cho Sun.

## Governance principles

1. DOTS may detect issues and propose goals independently; the human manager approves execution.
2. Self-development takes place in an isolated sandbox. No change becomes official without review and release approval.
3. The manager can edit, replace, revoke and restore modules, memories, models and rules.
4. Permissions follow least privilege. No silent privilege escalation or unapproved production action.
5. Every consequential action must be attributable, auditable and recoverable.
6. No always-on camera or microphone access by default. Sensor access requires explicit authorization and visible controls.
7. Safety, security and governance failures cannot be hidden by aggregate evaluation scores.

## System map

| Area | Responsibility |
|---|---|
| Human Governance | Authority, approvals, policy and release control |
| Central Nervous System (CNS) | Signal integration, perception, world model, reasoning, planning and coordination |
| Peripheral Nervous System (PNS) | Authorized input/output adapters and device interfaces |
| DCL | DOTS cognitive representation language, type system and runtime specification |
| Intelligence | Native intelligence research and controlled model adaptation |
| Memory | Episodic, semantic, procedural and affective memory services |
| Affect | Computational salience and attention prioritization |
| Infrastructure | Resource-aware operation within approved limits |
| Sandbox | Isolated experiments, self-improvement and validation |
| Security | Identity, permissions, isolation, audit, recovery and safety controls |
| Tests | Unit, integration, system, security and acceptance tests |

## Repository layout

```text
BOTS/
├── README.md
├── ARCHITECTURE/
├── DCL/
├── CORE/
├── NEURAL_SYSTEM/
├── MEMORY/
├── AFFECT/
├── INTELLIGENCE/
├── MODEL_GATEWAY/
├── INFRASTRUCTURE/
├── INTERFACE/
├── SANDBOX/
├── SECURITY/
├── TESTS/
└── DOCUMENTATION/
```

Directories will be introduced with their first real specification or implementation. A directory name is not evidence that a module is implemented.

## Development lifecycle

`Propose → Manager approval → Sandbox branch → Implement → Test → Independent evaluation → Release approval → Release → Monitor / rollback`

Changes to policy, permissions, official models, memory schemas or production infrastructure require explicit governance review.

## Technology direction

The current design direction is Rust for safety-critical core/runtime/compiler/sandbox components and Python for research, data preparation, training experiments and evaluation. This is a direction, not a claim that these components already exist. Specific frameworks, databases, vector indexes and deployment targets remain subject to documented evaluation.

## Status discipline

Every module and milestone must be labelled one of:
- **PLANNED** — agreed direction, not yet specified or implemented.
- **SPECIFIED** — a reviewed specification exists.
- **IMPLEMENTED** — source code exists.
- **TESTED** — named tests have actually run and results are recorded.
- **VALIDATED** — acceptance criteria and independent review have passed.
- **RELEASED** — approved for official use.

Never report a stage as tested or validated without reproducible evidence.

## First milestones

1. Establish the architecture and governance baseline.
2. Define system-wide contracts, identifiers, event envelopes and error semantics.
3. Specify CNS/PNS boundaries and authorization flow.
4. Specify memory model, provenance and lifecycle.
5. Specify DCL independently from general-purpose AL.
6. Define security threat model and sandbox boundary.
7. Create executable tests before claiming implementation readiness.

## Contribution and change control

- Keep architecture decisions and rationale in version control.
- Prefer small, reviewable changes with explicit acceptance criteria.
- Do not commit credentials, private keys, personal data or unlicensed datasets.
- Record source, license, provenance and limitations for external data and models.
- Breaking changes require versioned migration notes.
- Do not silently replace approved specifications.

## License

No project-wide open-source license has been selected yet. Until a license is added, all rights remain reserved by the applicable copyright holder.
