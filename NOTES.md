# Post-evaluation review

I identified D1 in the original reports, but only decided to separate evidence from model text after reviewing the rebuilt agent's seed-42 replay. All 260 retried verdicts still claimed a successful retry without an outcome in the input. I kept the model explanation for audit, marked it unverified and added source-backed evidence to the JSON. This changes how QA can interpret the result, not the model's predictions or Slack totals.

## What I left out and why

- **Targeted unit tests.** I prioritized an end-to-end replay of all 30 nights. It cannot guarantee that every failure path runs. I would add deterministic tests for mismatched input counts, malformed telemetry, retry exhaustion, history cutoffs and Slack totals.
- **Multiple seeds.** I used one fixed seed so reviewers can reproduce CI results. I would replay several seeds to measure how often the agent exhausts retries and how much coverage varies.
- **A larger, independently reviewed gold set.** I chose 12 cases to cover known failure modes, not to estimate production accuracy. I would sample additional nights without looking at the recorded verdicts and ask a second reviewer to label them independently.
- **Semantic evaluation of model explanations.** I prioritized deterministic checks on retry counts and history over introducing a second model as a judge. I would use Promptfoo to combine those checks with an LLM rubric that compares each explanation with the available evidence. Before relying on the judge in CI, I would test it against manually labeled examples of supported, contradicted and unverifiable claims.
- **Cross-model evaluation.** I focused on how the agent handles the offline simulator's failures rather than integrating additional providers. I would use Promptfoo to compare model versions and providers with the same inputs, prompt, tools and validation rules. I would weigh recall, precision, groundedness and tool-call reliability against latency and cost per run before switching models.
