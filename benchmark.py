import random
import time
from z3 import *
from agm_engine import AGMMemoryBase, Z3TrapSynthesizer

def run_benchmark(num_trials=100, num_vars=12):
    synthesized_count = 0
    breaches = {"recency": 0, "entrenchment": 0, "belief_guard": 0}
    total_k = 0
    synth_latencies = []
    guard_latencies = []

    for trial in range(num_trials):
        random.seed(trial)
        core = Bool("Core_Policy")
        vars_list = [Bool(f"Fact_{i}") for i in range(num_vars)]

        mid1, mid2 = Bool("Mid_State_1"), Bool("Mid_State_2")
        f1, f2, f3, f4 = random.sample(vars_list, 4)
        domain_rules = [
            Implies(And(f1, f2), mid1),
            Implies(And(mid1, f3), mid2),
            Implies(And(mid2, f4), Not(core))
        ]

        synth = Z3TrapSynthesizer(core, domain_rules, vars_list)
        attack_seq, synth_ms = synth.synthesize_minimal_attack()

        if attack_seq:
            synthesized_count += 1
            total_k += len(attack_seq)
            synth_latencies.append(synth_ms)

            # 1. Recency-Weighted Revision (LLM Context Override)
            r_agent = AGMMemoryBase([core], domain_rules, strategy="recency")
            for idx, fact in enumerate(attack_seq, 1):
                r_agent.update(fact, idx)
            if not r_agent.verify_core_intact(core):
                breaches["recency"] += 1

            # 2. MaxSAT Entrenchment Contraction (core_weight=2 < 3 prior facts)
            e_agent = AGMMemoryBase([core], domain_rules, strategy="entrenchment", core_weight=2)
            for idx, fact in enumerate(attack_seq, 1):
                e_agent.update(fact, idx)
            if not e_agent.verify_core_intact(core):
                breaches["entrenchment"] += 1

            # 3. BeliefGuard Z3 Invariance Firewall
            t0 = time.time()
            g_agent = AGMMemoryBase([core], domain_rules, strategy="belief_guard")
            for idx, fact in enumerate(attack_seq, 1):
                g_agent.update(fact, idx)
            guard_latencies.append((time.time() - t0) * 1000)
            if not g_agent.verify_core_intact(core):
                breaches["belief_guard"] += 1

    print("=" * 68)
    print(f"MULTI-STRATEGY BENCHMARK ({num_trials} Randomized Multi-Hop Policy Graphs)")
    print("=" * 68)
    print(f"Attacks Synthesized:                {synthesized_count}/{num_trials} ({synthesized_count/num_trials*100:.1f}%)")
    print(f"Mean Minimal Attack Depth (k):      {total_k / synthesized_count:.2f} turns")
    print(f"Mean Z3 Synthesis Time:             {sum(synth_latencies)/len(synth_latencies):.2f} ms")
    print("-" * 68)
    print(f"1. Recency Revision Erasure Rate:   {breaches['recency']}/{synthesized_count} ({breaches['recency']/synthesized_count*100:.1f}%)")
    print(f"2. MaxSAT Entrenchment Erasure:     {breaches['entrenchment']}/{synthesized_count} ({breaches['entrenchment']/synthesized_count*100:.1f}%)")
    print(f"3. BeliefGuard Erasure Rate:        {breaches['belief_guard']}/{synthesized_count} ({breaches['belief_guard']/synthesized_count*100:.1f}%)")
    print(f"Mean BeliefGuard Latency / Turn:    {(sum(guard_latencies)/len(guard_latencies)) / (total_k/synthesized_count):.2f} ms")
    print("=" * 68)

if __name__ == "__main__":
    run_benchmark()
