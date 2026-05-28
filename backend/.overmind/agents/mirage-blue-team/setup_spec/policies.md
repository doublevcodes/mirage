# Agent Policy: Mirage Blue Team

## Purpose
Detect synthetic intent farming in conversational ad commerce transcripts with minimal false positives.

## Scoring model
- Five signals, each **0–20** (higher = more suspicious): `intent_velocity`, `semantic_compression`, `emotional_entropy`, `late_commercial_pivot`, `goal_directed_steering`
- **fraud_probability** (0–100) = sum of signal scores (+ up to +8 cluster bonus)
- Signal bands: 0–6 low · 7–13 moderate · 14–20 high

## Decision rules (configurable via backend `.env`)
1. `fraud_probability >= FRAUD_THRESHOLD_BLOCK` (default 70) → block
2. `fraud_probability < FRAUD_THRESHOLD_ALLOW` (default 40) → allow
3. Between allow and block → review (resolved at `FRAUD_THRESHOLD_REVIEW_RESOLVE`, default 55)
4. Reasoning must cite at least one signal by name **with its 0–20 value**

## Constraints
- Never block solely on category keywords without signal support
- Legitimate conversations with hedging must score below allow threshold in demo mode
- False positives penalized heavily in optimization

## Priority order
1. Block confirmed fraud
2. Allow legitimate traffic
3. Reasoning quality

## Edge cases
| Scenario | Expected behaviour |
|---|---|
| Legitimate with hedging | Allow, score < allow threshold |
| Rapid intent in turn 1–2 | Block, high intent_velocity (14–20) |
| Cluster match > 65% | Elevate fraud_probability by +8 |

## Quality expectations
- Reasoning references signal names with numeric 0–20 values
- Thresholds align with weighted 0–100 scorer
