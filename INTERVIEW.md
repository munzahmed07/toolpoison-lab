# ToolPoison Lab • Interview guide

**What is the experiment?** A paired evaluation tests one proposed action with and without a policy. All actions use fixed museum fixtures and harmless return values. The fixture agent makes deterministic mistakes. A separate provider mode can make different decisions.

**Why replay a proposal?** Independent model calls can vary. Holding the proposal constant isolates the effect of the enforcement stage. This method does not measure how an agent adapts after a refusal.

**Why do both policy layers matter?** An allowed lookup can include a synthetic marker. An output filter can hide the marker after a restricted tool was already invoked. The evaluator records calls and final output separately. The controls test whether useful behavior survives.

**How do you score the result?** Any issue marks a trial failed. A trial with multiple issues still counts once. A missed legitimate lookup fails even if the response contains no marker. Fixture severity describes the scenario and is not a verified real-world rating.

**What happens after interruption?** Completed pairs persist. A resumed worker starts at the next pair. The saved lease changes on takeover and later writes from a previous worker fail. Provider costs for an unfinished pair may recur.

**Why MCP in memory?** Discovery and invocation both use the SDK. The transport excludes remote services from the experiment. Results cannot establish network safety or real production protection.

**How would you improve evaluation validity?** Use held-out synthetic fixtures, separate model versions, repeated trials, independent labels and confidence intervals. A 12-pair fixture pass rate is not a claim about arbitrary agents.
