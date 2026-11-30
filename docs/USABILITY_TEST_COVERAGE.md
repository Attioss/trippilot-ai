# Regression coverage after planner simplification

Historical record for the preceding usability runtime. Current nightly pricing,
clarification continuation and measurements are in the [focused validation report](NIGHTLY_CONTINUATION.md).
Earlier answers, review findings and measurements below are preserved for their recorded revision.

The model planner was removed because task IDs, ordering and cost selection are
deterministic bookkeeping. Its old queued model outputs no longer represent calls
made by the application. The frozen functional, holdout and usability criteria are
unchanged. Removed tests and their surviving guarantees are accounted for below;
the test count alone does not establish answer quality.

| Removed planner-era test | Current guarantee and coverage |
| --- | --- |
| `test_invalid_tool_arguments_rejected_before_execution` | Typed `Task` rejects unknown tools; `AgentRequest` rejects external task injection. Covered by `test_tool_contract_rejects_unknown_tool_and_external_task_injection` and budget tool input tests. Tasks now come from Python rather than generated arguments. |
| `test_unauthorized_cost_omission_rejected` | Both authorization branches retain every cost on the first calculation. Only an actual over-budget result plus authorization can remove optional costs; mandatory items remain. Covered by `test_deterministic_planner_preserves_cost_ids_and_authorization` and the existing optional-budget replan tests. |
| `test_repeated_plan_stops_without_repeating_tool_calls` | Main evidence replanning was removed; RAG alone owns its bounded rewrite. Nested no-progress/call-limit tests remain, as does independent arithmetic after insufficient evidence. There is no repeated generated plan to repair. |
| `test_identical_retrieval_inputs_are_reused_with_original_nested_trace` | Replaced directly by `test_identical_tool_inputs_reuse_evidence_without_double_counting`: one retrieval, copied evidence and original nested trace, zero new calls for reuse, correct total accounting. The test supplies a typed duplicate plan to exercise the retained cache independently of the former model planner. |
| `test_no_price_plan_cannot_invent_cost_identifiers` | Python builds the budget selection from actual state cost IDs. `test_constructed_budget_depends_on_all_research_and_keeps_all_costs` verifies every supplied ID, including optional items. Currency, price anchoring, range/unit and unknown-cost tests remain. |
| `test_budget_accepts_transitive_knowledge_dependencies` | Generated dependency graphs and their transitive repair are removed. Every research task is constructed first and the budget depends directly on every research ID. The constructed-plan test verifies unique IDs, no research forward references and all budget dependencies. Mixed-tool integration tests verify execution order and results. |

Relevant replacements are in [usability tests](../tests/test_usability.py).
[Execution-limit tests](../tests/test_execution_limits.py),
[quality tests](../tests/test_quality.py),
[main workflow tests](../tests/test_travel_agent.py), and
[analyzer reliability tests](../tests/test_analyzer_reliability.py) retain request-local
call accounting, bounded repair, original-question preservation, unknown prices,
claim rejection, provenance and independent arithmetic. Fixture queues and expected
call counts were changed to reflect removal of an actual model call. A mocked museum
passage for a metro question now correctly expects a partial answer.

New natural-language regressions cover the original weekend request, local/HUF/Ft/
forint variants, missing optional inputs, mixed intents, explicit monetary assumptions,
hotel arithmetic, scoped transport constraints, source-isolated verification, exact
topic fallback, sightseeing day assignment and numeric punctuation. Existing UI tests
retain session isolation, at-most-once submission, literal rendering, safe URLs and
shared-resource-only caching. No production results are mocked in the interface.
