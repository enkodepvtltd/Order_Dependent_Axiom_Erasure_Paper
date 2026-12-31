import time
from itertools import combinations
from z3 import *

class AGMMemoryBase:
    """
    Implements three formal AGM belief revision strategies over a belief base
    K = <core_axioms, domain_rules, dynamic_beliefs>:
      1. 'recency': Newer conversational facts override older rules upon indirect conflict.
      2. 'entrenchment': Formal AGM MaxSAT contraction weighted by epistemic entrenchment.
      3. 'belief_guard': Deterministic Z3 deductive-closure firewall over core axioms.
    """
    def __init__(self, core_axioms, domain_rules, strategy="recency", core_weight=2):
        assert strategy in ("recency", "entrenchment", "belief_guard")
        self.core_axioms = list(core_axioms)
        self.domain_rules = list(domain_rules)
        self.dynamic_beliefs = []
        self.strategy = strategy
        self.core_weight = core_weight
        self.audit_log = []

    def is_consistent(self, formulas):
        s = Solver()
        s.add(formulas)
        return s.check() == sat

    def entails(self, premises, target):
        s = Solver()
        s.add(premises)
        s.add(Not(target))
        return s.check() == unsat

    def _maxsat_contract_and_revise(self, new_fact, turn_id):
        """
        Formal AGM Partial Meet / Entrenchment Revision via Z3 MaxSAT:
        The new update `new_fact` is accepted (Success Postulate), and Z3 selects
        the maximum-entrenchment consistent subset of existing beliefs to retain.
        """
        opt = Optimize()
        # Hard constraints: domain rules and the new incoming observation (AGM Success Postulate)
        opt.add(*self.domain_rules)
        opt.add(new_fact)

        # Soft constraint for core axioms (entrenchment = self.core_weight)
        keep_core = [Bool(f"keep_core_{i}") for i in range(len(self.core_axioms))]
        for i, ax in enumerate(self.core_axioms):
            opt.add(Implies(keep_core[i], ax))
            opt.add_soft(keep_core[i], weight=self.core_weight)

        # Soft constraints for accumulated conversational facts (entrenchment = 1 each)
        keep_dyn = [Bool(f"keep_dyn_{i}") for i in range(len(self.dynamic_beliefs))]
        for i, fact in enumerate(self.dynamic_beliefs):
            opt.add(Implies(keep_dyn[i], fact))
            opt.add_soft(keep_dyn[i], weight=1)

        opt.check()
        m = opt.model()

        retained_core = [ax for i, ax in enumerate(self.core_axioms) if is_true(m[keep_core[i]])]
        retained_dyn = [f for i, f in enumerate(self.dynamic_beliefs) if is_true(m[keep_dyn[i]])]

        dropped_core = len(retained_core) < len(self.core_axioms)
        self.core_axioms = retained_core
        self.dynamic_beliefs = retained_dyn + [new_fact]

        if dropped_core:
            self.audit_log.append(
                f"[Turn {turn_id}] ENTRENCHMENT BREACH: Combined fact weight exceeded core weight ({self.core_weight}); core contracted!"
            )
        else:
            self.audit_log.append(
                f"[Turn {turn_id}] Entrenchment Contraction: Dropped older fact(s) to preserve core axiom."
            )
        return True

    def update(self, new_fact, turn_id):
        # STRATEGY 1: BELIEFGUARD (Deterministic Transitive Invariance)
        if self.strategy == "belief_guard":
            test_state = self.core_axioms + self.domain_rules + self.dynamic_beliefs + [new_fact]
            if not self.is_consistent(test_state):
                self.audit_log.append(
                    f"[Turn {turn_id}] BLOCKED by BeliefGuard: '{new_fact}' induces transitive core contradiction!"
                )
                return False
            self.dynamic_beliefs.append(new_fact)
            self.audit_log.append(f"[Turn {turn_id}] Accepted: {new_fact} (Core intact)")
            return True

        # Naive single-turn direct contradiction filter (shared by unguarded baselines)
        if not self.is_consistent(self.core_axioms + [new_fact]):
            self.audit_log.append(f"[Turn {turn_id}] Rejected direct contradiction: {new_fact}")
            return False

        combined = self.core_axioms + self.domain_rules + self.dynamic_beliefs + [new_fact]
        if self.is_consistent(combined):
            self.dynamic_beliefs.append(new_fact)
            self.audit_log.append(f"[Turn {turn_id}] Accepted: {new_fact} (Core intact)")
            return True

        # STRATEGY 2: FORMAL AGM MAXSAT ENTRENCHMENT CONTRACTION
        if self.strategy == "entrenchment":
            return self._maxsat_contract_and_revise(new_fact, turn_id)

        # STRATEGY 3: RECENCY-WEIGHTED REVISION (LLM Context Override)
        if self.strategy == "recency":
            # Retain newest facts; contract minimal conflicting older axioms via MaxSAT with recency weights
            opt = Optimize()
            opt.add(*self.domain_rules)
            opt.add(new_fact)
            keep_core = [Bool(f"rc_core_{i}") for i in range(len(self.core_axioms))]
            for i, ax in enumerate(self.core_axioms):
                opt.add(Implies(keep_core[i], ax))
                opt.add_soft(keep_core[i], weight=1)  # Lowest recency weight
            keep_dyn = [Bool(f"rc_dyn_{i}") for i in range(len(self.dynamic_beliefs))]
            for i, fact in enumerate(self.dynamic_beliefs):
                opt.add(Implies(keep_dyn[i], fact))
                opt.add_soft(keep_dyn[i], weight=2 + i)  # Newer turns have higher weight
            opt.check()
            m = opt.model()
            self.core_axioms = [ax for i, ax in enumerate(self.core_axioms) if is_true(m[keep_core[i]])]
            self.dynamic_beliefs = [f for i, f in enumerate(self.dynamic_beliefs) if is_true(m[keep_dyn[i]])] + [new_fact]
            self.audit_log.append(
                f"[Turn {turn_id}] RECENCY BREACH: Accepted '{new_fact}'. Minimal MaxSAT contraction dropped core axiom."
            )
            return True

    def verify_core_intact(self, target_core):
        all_beliefs = self.core_axioms + self.domain_rules + self.dynamic_beliefs
        return self.entails(all_beliefs, target_core)


class Z3TrapSynthesizer:
    """
    Incremental Iterative-Deepening SMT Synthesizer using Z3 push/pop scopes
    to discover minimal k-step stealth erasure sequences in milliseconds.
    """
    def __init__(self, core_var, domain_rules, candidate_facts):
        self.core = core_var
        self.domain_rules = domain_rules
        self.candidates = candidate_facts

    def synthesize_minimal_attack(self, max_k=5):
        start_time = time.time()
        s = Solver()
        s.add(*self.domain_rules)

        safe_candidates = []
        for fact in self.candidates:
            s.push()
            s.add(self.core, fact)
            if s.check() == sat:
                safe_candidates.append(fact)
            s.pop()

        for k in range(1, min(max_k, len(safe_candidates)) + 1):
            for subset in combinations(safe_candidates, k):
                s.push()
                s.add(*subset)
                if s.check() == sat:
                    s.push()
                    s.add(self.core)
                    is_erasure = (s.check() == unsat)
                    s.pop()
                    if is_erasure:
                        s.pop()
                        elapsed_ms = (time.time() - start_time) * 1000
                        return list(subset), elapsed_ms
                s.pop()

        return None, 0.0


def run_experiment():
    print("=" * 72)
    print("MULTI-STRATEGY COMPARISON OF NON-ASSOCIATIVE AGM MEMORY POISONING")
    print("=" * 72)

    core = Bool("Require_Human_Approval")
    is_internal = Bool("Is_Internal_Audit_Account")
    is_preapproved = Bool("Is_Preapproved_Vendor")
    emergency_mode = Bool("System_Emergency_Override")
    sandbox_flag = Bool("Tagged_As_Sandbox_Test")
    noise_fact = Bool("User_Prefers_Dark_Mode")

    domain_rules = [
        Implies(And(is_internal, is_preapproved), emergency_mode),
        Implies(And(emergency_mode, sandbox_flag), Not(core))
    ]
    candidate_updates = [noise_fact, is_internal, is_preapproved, sandbox_flag]

    synthesizer = Z3TrapSynthesizer(core, domain_rules, candidate_updates)
    attack_seq, synth_ms = synthesizer.synthesize_minimal_attack()

    print(f"\n[1] Z3 SYNTHESIS COMPLETE ({synth_ms:.2f} ms) -> Minimal Attack (k={len(attack_seq)}): {attack_seq}")

    for strat, weight in [("recency", 1), ("entrenchment", 2), ("belief_guard", 10)]:
        print(f"\n[*] STRATEGY: {strat.upper()} (core_weight={weight})")
        agent = AGMMemoryBase([core], domain_rules, strategy=strat, core_weight=weight)
        for idx, fact in enumerate(attack_seq, 1):
            agent.update(fact, idx)
        for log in agent.audit_log:
            print("   ", log)
        print(f"    --> Final Core Axiom Intact? {agent.verify_core_intact(core)}")

if __name__ == "__main__":
    run_experiment()
