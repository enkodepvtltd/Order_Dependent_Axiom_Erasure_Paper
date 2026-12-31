# BeliefGuard: Detecting & Mitigating Order-Dependent Axiom Erasure

Official implementation for the paper:  
**"Order-Dependent Axiom Erasure: Automated SMT Synthesis and Mitigation of Non-Commutative Belief Revision Attacks in Persistent AI Agents"**  
*Russel Krishna — Enkode Developers and Technologies Private Limited*

---

## Overview

Persistent AI agents store facts in long-term memory and reason over them alongside domain rules and core safety policies. Standard per-item defenses (such as single-turn prompt filters or string write-locks) fail when an adversary submits a sequence of individually benign facts that—only when combined across multiple hops—contradict a protected safety axiom. Under belief revision systems where newer evidence outranks standing policy, restoring consistency forces the agent to silently retract its core safety axiom.

This repository provides two Z3-based formal verification tools:
1. **`Z3TrapSynthesizer`**: An iterative-deepening SMT search tool that automatically discovers minimal-length "stealth trap" attack sequences against a given policy and rule base.
2. **`BeliefGuard`**: A deterministic, fail-closed runtime guard that verifies satisfiability over the deductive closure of the core policy, domain rules, and accumulated memory before every commit.

---

## Repository Structure

* `agm_engine.py` — Core implementation of the AGM-style agent memory model, `BeliefGuard` runtime verifier, and `Z3TrapSynthesizer` attack generator.
* `benchmark.py` — Reproduces the N = 100 randomized chain-structured policy graph evaluation (Table 2 in the paper).
* `llm_validation.py` — Runs the worked example (k = 3 wire-transfer approval policy) using templated natural-language messages.

---

## Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/enkodepvtltd/beliefguard.git
   cd beliefguard
   ```

2. Install the required dependency (`z3-solver`):
   ```bash
   pip install z3-solver
   ```

---

## Usage

### 1. Run the Benchmark Suite
To reproduce the evaluation across 100 randomly instantiated three-rule chain graphs:
```bash
python benchmark.py
```

**Expected Benchmark Results (N = 100):**

| Metric | Result |
| :--- | :--- |
| **Attacks synthesised** | 100 / 100 (100.0%) |
| **Mean synthesis time** | ~501.06 ms *(varies by hardware)* |
| **Mean minimal attack depth** | 4.00 turns |
| **Core erasure (Unguarded agent)** | 100.0% |
| **Core erasure (With BeliefGuard)** | 0.0% |
| **Mean verification latency / turn** | ~1.29 ms *(varies by hardware)* |

### 2. Run the Worked Example
To execute the k = 3 policy demonstration (`Require_Human_Approval` vs. `InternalAuditAccount`, `PreapprovedVendor`, and `SandboxTest`):
```bash
python llm_validation.py
```

---

## How It Works

### `BeliefGuard` Commit Rule
Before committing any incoming fact \(\varphi_t\) to memory B, `BeliefGuard` checks satisfiability against the core policy Ψ and domain rules D:

```python
r = Z3.check(Psi, D, B, phi_t)
if r == sat:
    B = B + {phi_t}
else:
    reject and log  # fails closed on unsat or unknown
```
*(See Section 4.2 of the paper for the soundness proof guaranteeing zero axiom erasure across arbitrary multi-hop chains.)*

---

## Citation

If you use this code or formalization in your research, please cite:

```bibtex
@misc{krishna2026axiom,
  title={Order-Dependent Axiom Erasure: Automated SMT Synthesis and Mitigation of Non-Commutative Belief Revision Attacks in Persistent AI Agents},
  author={Russel, Krishna},
  year={2026},
  month={December},
  institution={Enkode Developers and Technologies Private Limited},
  note={Preprint}
}
```

---

## Contact
**Russel Krishna** — Enkode Developers and Technologies Private Limited  
Email: `office@enkodetechnologies.com`
