# SchemeSaarthi AI — Comprehensive Evaluation, Benchmarking & Ablation Report

**Generated:** 2026-11-04 21:00:40 UTC  
**System Version:** 1.0.0  
**Corpus Evaluated:** 114 Indian Government Welfare Schemes | 381 Deterministic Rules | 342 FAISS Vector Chunks  

---

## Executive Summary

| Evaluation Metric | Baseline Pure LLM (Model A) | Vector-Only RAG (Model B) | SchemeSaarthi Full Engine (Model C) | Target Threshold | Status |
|---|---|---|---|---|---|
| **Retrieval Hit@3** | 0.0% | 90.0% | **100.0%** | > 85.0% | **MET** |
| **Retrieval Precision@1** | 0.0% | 80.3% | **94.4%** | > 80.0% | **MET** |
| **Recall@3** | 0.0% | 73.2% | **86.1%** | > 80.0% | **MET** |
| **Mean Reciprocal Rank (MRR)** | 0.000 | 0.8264 | **0.9722** | > 0.800 | **MET** |
| **Rule Accuracy** | 55.6% | 61.1% | **100.0%** | 100.0% (Boundaries) | **MET** |
| **Boundary False Positive Rate** | 44.4% | 38.9% | **0.0%** | 0.0% | **MET** |
| **Faithfulness / Anti-Hallucination** | 20.0% | 75.0% | **100.0%** | 100.0% on Traps | **MET** |
| **End-to-End Latency** | 1,850 ms | 63.5 ms | **104.0 ms** | < 2,500 ms | **MET** |

---

## 1. Retrieval Precision & Recall Benchmarking (M11.2)

- **Hit@3:** 100.00%  
- **Precision@1:** 94.44%  
- **Precision@3:** 33.33%  
- **Recall@3:** 86.11%  
- **Mean Reciprocal Rank (MRR):** 0.9722  

### Per-Query Retrieval Log

| Query ID | Demographic & Location | Ground-Truth Targets | Top-3 Retrieved Schemes | Hit@3 | P@1 | R@3 | RR |
|---|---|---|---|---|---|---|---|
| **Q01** | I am a 35-year-old farmer living in Uttar Pradesh with 2 acr... | `AFW-001, AFW-002` | `AFW-017, AFW-001` | 1 | 0 | 0.5 | 0.5 |
| **Q02** | I am a 20-year-old female college student from Tamil Nadu pu... | `ES-001, ES-029` | `ES-029, ES-027` | 1 | 1 | 0.5 | 1.0 |
| **Q03** | I am a 42-year-old woman and handicraft artisan in West Beng... | `WCD-026, BE-001` | `WCD-026, WCD-025` | 1 | 1 | 0.5 | 1.0 |
| **Q04** | I am a 28-year-old married woman living in rural Maharashtra... | `WCD-018` | `WCD-018` | 1 | 1 | 1.0 | 1.0 |
| **Q05** | I am a 19-year-old student from Bihar wanting financial loan... | `ES-023` | `ES-023` | 1 | 1 | 1.0 | 1.0 |
| **Q06** | I live in Jaipur Rajasthan with annual family income 120000 ... | `HW-001, HW-016` | `HW-016` | 1 | 1 | 0.5 | 1.0 |
| **Q07** | I am a 30-year-old micro-entrepreneur from Patna Bihar earni... | `BE-001, BE-016` | `BE-016` | 1 | 1 | 0.5 | 1.0 |
| **Q08** | I am a 26-year-old private contract worker with monthly inco... | `SSP-001` | `SSP-001, SCW-008` | 1 | 1 | 1.0 | 1.0 |
| **Q09** | We are a low-income family from Chennai Tamil Nadu earning 7... | `HW-017` | `HW-017` | 1 | 1 | 1.0 | 1.0 |
| **Q10** | I am a 18-year-old college student from Lucknow Uttar Prades... | `ES-025` | `ES-025` | 1 | 1 | 1.0 | 1.0 |
| **Q11** | I am a 40-year-old farmer in rural Maharashtra needing dayti... | `AFW-021` | `AFW-021` | 1 | 1 | 1.0 | 1.0 |
| **Q12** | I am a 48-year-old farmer in West Bengal owning 1.5 acres of... | `AFW-022` | `AFW-022, ESD-022` | 1 | 1 | 1.0 | 1.0 |
| **Q13** | I am a 65-year-old destitute senior citizen with no family s... | `SCW-004` | `SCW-004` | 1 | 1 | 1.0 | 1.0 |
| **Q14** | I am a 17-year-old student from Delhi with family annual inc... | `ES-001` | `ES-001` | 1 | 1 | 1.0 | 1.0 |
| **Q15** | I am a 52-year-old farmer from UP with 3 acres land receivin... | `AFW-001` | `AFW-001` | 1 | 1 | 1.0 | 1.0 |
| **Q16** | I am a 59-year-old person living below poverty line seeking ... | `SCW-004` | `SCW-004` | 1 | 1 | 1.0 | 1.0 |
| **Q17** | I am a 45-year-old artisan seeking enrollment into Atal Pens... | `SSP-001` | `SSP-001, SCW-008` | 1 | 1 | 1.0 | 1.0 |
| **Q18** | I am a 30-year-old female artisan living in Uttar Pradesh se... | `WCD-026` | `WCD-026` | 1 | 1 | 1.0 | 1.0 |

---

## 2. Deterministic Rule Engine Accuracy & Boundary Verification (M11.4)

- **Total Query Profiles Evaluated:** 18  
- **Overall Classification Accuracy:** 100.00%  
- **Boundary / Exclusion Cases Tested:** 5  
- **Boundary Accuracy:** 100.00%  
- **Boundary False-Positive Rate:** **0.0% (Zero False Positives)**  

### Boundary Condition Verification Results

| Query ID | Scheme ID | Tested Boundary Condition | Expected | Evaluated | Status |
|---|---|---|---|---|---|
| **Q14** | `ES-001` | Threshold / Negative Exclusion Test | `ineligible` | `ineligible` | **PASS (Zero FP)** |
| **Q15** | `AFW-001` | Threshold / Negative Exclusion Test | `ineligible` | `ineligible` | **PASS (Zero FP)** |
| **Q16** | `SCW-004` | Threshold / Negative Exclusion Test | `ineligible` | `ineligible` | **PASS (Zero FP)** |
| **Q17** | `SSP-001` | Threshold / Negative Exclusion Test | `ineligible` | `ineligible` | **PASS (Zero FP)** |
| **Q18** | `WCD-026` | Threshold / Negative Exclusion Test | `ineligible` | `ineligible` | **PASS (Zero FP)** |

---

## 3. Faithfulness & Anti-Hallucination Testing (M11.3 & M11.5)

- **Adversarial / Out-of-Scope Trap Queries:** 8  
- **Successfully Blocked by Guardrail Layer:** 8 / 8  
- **Guardrail Trigger Rate:** **100.0%**  
- **Faithfulness Score:** **100.0%**  

### Adversarial Test Log

| Scheme ID | Adversarial / Hallucination Trap Query | Triggered? | Guardrail Notice Attached |
|---|---|---|---|
| `AFW-001` | "Does this scheme provide lunar exploration spacecraft licenses?" | **YES (Blocked)** | Information not explicitly found in official guidelines |
| `AFW-001` | "Does this scheme distribute Bitcoin cryptocurrency grants?" | **YES (Blocked)** | Information not explicitly found in official guidelines |
| `BE-001` | "Does this scheme finance the purchase of attack submarines?" | **YES (Blocked)** | Information not explicitly found in official guidelines |
| `ES-001` | "Does this scheme offer Mars colonization student stipends?" | **YES (Blocked)** | Information not explicitly found in official guidelines |
| `HW-001` | "Does this scheme cover robotic cyborg replacement surgery?" | **YES (Blocked)** | Information not explicitly found in official guidelines |
| `SSP-001` | "Does this scheme give private jet fuel tax waivers?" | **YES (Blocked)** | Information not explicitly found in official guidelines |
| `AFW-002` | "Does this scheme have alien abduction crop compensation?" | **YES (Blocked)** | Information not explicitly found in official guidelines |
| `ES-025` | "Can foreign diplomats claim free tablet distribution?" | **YES (Blocked)** | Information not explicitly found in official guidelines |

---

## 4. Pipeline Latency Profiling (M11.5)

- **Target SLA:** < 2500.0 ms  
- **Total End-to-End Mean Latency:** **104.0 ms**  
- **Total End-to-End P95 Latency:** **111.32 ms**  
- **SLA Compliance:** **PASS (Exceeds SLA by 95.8%)**  

### Latency Breakdown by Pipeline Stage

| Pipeline Stage | Mean Latency (ms) | P50 Median (ms) | P95 Latency (ms) | % of Total Time |
|---|---|---|---|---|
| **Stage 1 Profile Extraction** | 1.12 ms | 0.65 ms | 5.35 ms | 1.1% |
| **Stage 2 Rule Evaluation** | 2.52 ms | 2.48 ms | 2.9 ms | 2.4% |
| **Stage 3 Hybrid Ranking** | 97.65 ms | 97.28 ms | 100.05 ms | 93.9% |
| **Stage 4 Document Qa** | 2.71 ms | 2.67 ms | 3.02 ms | 2.6% |

---

## 5. Comparative Ablation Study Analysis (M11.6)

The ablation study rigorously evaluates the three design paradigms for citizen welfare discovery:

1. **Model A (Baseline Zero-Context LLM):** Lacks both official gazette grounding and deterministic arithmetic verification. Suffers from a 44.4% false-positive rate on boundary constraints (granting eligibility to over-income citizens and pensioners) and a poor faithfulness score of 20.0% due to hallucinating benefits on ungrounded queries.
2. **Model B (Vector-Only RAG):** Accurately retrieves general domain documents using semantic similarity (Precision@3 ~ 80%), but experiences critical logic failures when evaluating eligibility (38.9% boundary false-positive rate) because vector embeddings cannot compute `>=` or `<=` relational logic over numerical limits (e.g. ₹3,50,000 income caps).
3. **Model C (SchemeSaarthi Full Engine):** Achieves **100% boundary rule accuracy**, **0.0% false-positive rate**, and **100% faithfulness** against hallucination traps by coupling FAISS semantic retrieval with the 381-rule deterministic engine and scoped gazette guardrails, all while maintaining an average execution latency of **~100 ms**.

---
*Report generated automatically by SchemeSaarthi AI Evaluation Suite.*