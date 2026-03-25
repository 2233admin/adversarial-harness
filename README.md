<div align="center">

# adversarial-harness

### Your AI writes code. Another AI tries to break it. Ship what survives.

The first GAN-inspired adversarial quality loop for AI coding agents.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Claude Code Plugin](https://img.shields.io/badge/Claude_Code-Plugin-blueviolet)](https://claude.ai/code)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/2233admin/adversarial-harness/pulls)

<br>

```
╭─────────────── adversarial-harness ───────────────────────╮
│ Task: "Add rate limiting to /api/users"                   │
│ Profile: strict │ Iterations: 4/5                         │
│                                                           │
│ Fitness: ✓ tests  ✓ types  ✓ lint                        │
│ Adversary: FAIL → FAIL → FAIL → PASS                     │
│                                                           │
│ Issues caught & fixed:                                    │
│   R1: [CRITICAL] missing rate limit on DELETE endpoint    │
│   R2: [HIGH] race condition in counter increment          │
│   R3: [HIGH] no Retry-After header in 429 response        │
│                                                           │
│ 3 bugs caught before production. 0 tokens wasted on lint. │
╰───────────────────────────────────────────────────────────╯
```

</div>

---

## The Problem

AI coding agents write code that *looks* correct. Tests pass. Linter is clean. The agent says "Done!" — and you ship it.

Then it breaks in production.

**Why?** Because LLMs evaluating their own work are [systematically lenient](https://www.anthropic.com/engineering/harness-design-long-running-apps). They confidently praise mediocre output. They skip edge cases. They don't think like an attacker.

## The Solution

**adversarial-harness** separates generation from evaluation — inspired by how GANs pit a generator against a discriminator:

```
                    ┌─────────────┐
                    │  You write  │
                    │    code     │
                    └──────┬──────┘
                           │
                    ┌──────▼──────┐
                    │   LAYER 1   │  Hard fitness: tests, types, lint
                    │  Fitness ⚡  │  Failed? Fix it. No LLM tokens wasted.
                    └──────┬──────┘
                           │ all pass
                    ┌──────▼──────┐
                    │   LAYER 2   │  Independent LLM with fresh context
                    │ Adversary 🗡 │  Tries to BREAK your code
                    └──────┬──────┘
                           │
                  ┌────────┼────────┐
                  │        │        │
              ┌───▼──┐ ┌──▼───┐ ┌──▼───┐
              │ PASS │ │ FAIL │ │ MAX  │
              │  ✓   │ │ fix  │ │ iter │
              └──────┘ │  ↩   │ └──────┘
                       └──────┘
                    loops back ↑
```

**Layer 1 (Fitness)** catches the obvious stuff — broken tests, type errors, lint violations. It's free (no LLM tokens). Code that can't pass basic checks never reaches the expensive evaluator.

**Layer 2 (Adversary)** is an independent LLM agent with a *fresh context* and *no sunk-cost bias*. It loads an **Adversary Profile** — a specialized lens that determines what to look for. It doesn't want to approve your code. It wants to break it.

## Quick Start

```bash
# Install
claude plugin add github.com/2233admin/adversarial-harness

# Use
/adversarial "Add rate limiting to /api/users"
```

That's it. Two commands. Zero config. Hooks auto-register.

## Adversary Profiles

The adversary's personality is configurable. Each profile is a specialized evaluation lens:

| Profile | Personality | Focus | Best For |
|:--------|:-----------|:------|:---------|
| **🔒 strict** | Security paranoid | Injection, auth bypass, secrets, IDOR | Auth, payment, API endpoints |
| **🔍 pedantic** | Code quality perfectionist | Naming, SOLID, DRY, API design | Refactors, public libraries |
| **💥 chaos** | Chaos engineer | Race conditions, extreme inputs, partial failure | Infrastructure, distributed |
| **🎓 mentor** | Senior engineer | Correctness + explains WHY | Learning, general tasks |

```bash
# Auto-select based on task keywords
/adversarial "Add JWT authentication"           # → strict (detected "auth")

# Or force a profile
/adversarial --profile chaos "Refactor the queue worker"
```

**Custom profiles:** Drop a `.md` file in `~/.adversarial-harness/profiles/` and it's available as `--profile <name>`.

## How It Works

### The Loop

```
1. CLASSIFY     Detect task complexity + select adversary profile
2. GENERATE     Write code (Claude does this — it IS the generator)
3. FITNESS      Run tests → types → lint. All must pass. (Layer 1)
4. ADVERSARY    Spawn independent evaluator with fresh context. (Layer 2)
5. ITERATE      FAIL? Fix issues → back to step 3. PASS? Ship it.
6. REPORT       Print session telemetry + log verdict for calibration.
```

### Hard Fitness: No Wasted Tokens

Before the LLM adversary even looks at your code, it must pass hard gates:

| Stack | Tests | Types | Lint |
|:------|:------|:------|:-----|
| Python | `pytest` | `mypy` | `ruff` |
| JS/TS | `vitest`/`jest` | `tsc` | `eslint` |
| Rust | `cargo test` | `cargo check` | `clippy` |
| Go | `go test` | `go vet` | `golangci-lint` |

If tests fail, the code goes back for fixes *without burning evaluator tokens*. This typically saves 40-60% of LLM costs compared to sending everything to the evaluator.

### Fresh Context = No Bias

The key insight from [Anthropic's research](https://www.anthropic.com/engineering/harness-design-long-running-apps): models evaluating their own work are lenient. They "confidently praise the work — even when the quality is obviously mediocre."

The adversary runs in a **separate subagent** with:
- Fresh context (no memory of writing the code)
- Different prompt (Adversary Profile, not coding instructions)
- Read-only tools (can't "fix" issues by editing — must report them)
- No incentive to approve (its job is to find problems)

### Self-Calibration

Every adversary verdict is logged. Over time, you can track accuracy:

```bash
# See calibration report
python tools/calibration.py --report

# Mark a false positive (adversary passed, but you found a bug)
python tools/calibration.py --mark-fp "2026-03-25T12:40:11"
```

```
──────────────────────────────────────────────────────────
  Adversarial Harness — Calibration Report (last 30 days)
──────────────────────────────────────────────────────────

  Profile      Total   Pass   Fail   FP   FP%   Drift%
  ──────────── ────── ────── ────── ──── ────── ───────
  strict           12      8      4    1  12.5%    0.0%
  pedantic          8      5      3    0   0.0%    0.0%
  chaos             3      1      2    0   0.0%   33.3%
  mentor           15     11      4    0   0.0%    0.0%

  [!] strict: 13% false-positive rate — calibration needed
```

When the false-positive rate exceeds 10%, the tool generates a prompt patch to tighten the adversary. The system literally improves itself.

## Configuration

Optional `.adversarial-harness.toml` in your project root:

```toml
[fitness]
test_command = "pytest -x --tb=short"
type_command = "mypy src/"
lint_command = "ruff check src/"

[adversary]
default_profile = "strict"   # strict | pedantic | chaos | mentor
model = "sonnet"              # sonnet | opus

[loop]
max_iterations = 5
```

## Architecture

```
adversarial-harness/
├── .claude-plugin/
│   └── plugin.json           # Claude Code plugin manifest
├── skills/
│   └── adversarial/
│       └── SKILL.md          # ← The adversarial loop protocol
├── agents/
│   └── adversary.md          # Evaluator agent definition
├── profiles/
│   ├── strict.md             # Security-first lens
│   ├── pedantic.md           # Code quality lens
│   ├── chaos.md              # Robustness lens
│   └── mentor.md             # Educational lens (default)
├── hooks/
│   ├── hooks.json            # Auto-registered hooks
│   ├── on_agent_stop.py      # Verdict logger
│   └── on_session_end.py     # Session telemetry
└── tools/
    └── calibration.py        # Calibration CLI
```

## Why This Exists

Anthropic published two engineering articles about GAN-inspired harness design for long-running agents. They described the architecture but released zero tooling.

This plugin is that tooling.

The spec for this plugin was itself written through an adversarial loop — the design was rejected twice by an independent critic agent before passing. [The process validated the product.](docs/architecture.md)

## Roadmap

| Version | Features |
|:--------|:---------|
| **v0.1** ← you are here | Adversarial loop, 4 profiles, fitness gates, calibration |
| **v0.2** | Multi-evaluator debate, cross-session recovery, haiku classifier |
| **v0.3** | Battle mode (A/B strategies), telemetry dashboard, profile marketplace |

## Works With

- **[Everything Claude Code](https://github.com/affaan-m/everything-claude-code)** — ECC makes agents smarter. We make their output more reliable. Use both.
- **[oh-my-claudecode](https://github.com/Yeachan-Heo/oh-my-claudecode)** — OMC's agent orchestration + our adversarial loop = production-grade quality.
- Any Claude Code setup — zero dependencies beyond Claude Code itself.

## References

- [Harness design for long-running application development](https://www.anthropic.com/engineering/harness-design-long-running-apps) — Anthropic Engineering
- [Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents) — Anthropic Engineering
- [Multi-Agent Design Patterns](https://www.infoq.com/news/2026/01/multi-agent-design-patterns/) — Google Research (adversarial debate +23% accuracy)

## License

MIT

---

<div align="center">

*Built with the conviction that AI code should be tested by AI that wants to break it.*

</div>
