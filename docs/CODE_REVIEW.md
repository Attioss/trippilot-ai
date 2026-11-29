# Focused final code review

This review covers the current runtime, tests, dynamic entry points and deployment.
It is not penetration testing, a complete CVE audit or independent factual certification.
The [historical packaging review](history/PHASE_8_CODE_REVIEW.md) is retained separately;
current measurements and failures are in the [quality report](../data/QUALITY_IMPROVEMENT_REPORT.md).

| Severity | Finding | Disposition / evidence |
| --- | --- | --- |
| High, test credibility, resolved | The test client converted old excerpt/accepted schemas and automatically approved every verifier claim if no verdict was queued. This concealed obsolete fixtures and missing verification calls. | Removed all conversion/approval branches. Tests now queue current intent/claim/check contracts explicitly. Added missing-verdict fallback and independent support/relevance rejection coverage. Runtime unchanged. |
| Medium, duplication, resolved | Six modules repeated the same network-blocking autouse fixture. | One shared guard in test conftest protects the entire offline suite; explicit live smoke scripts stay separate. |
| Medium, quality, open | Per-claim reference alignment can be wrong even when another passage supports the statement (f02). The reasoning verifier also accepted unsupported history framing in holdout h04. | Exact sources/IDs/numeric guards remain; no entailment guarantee. Both failures remain in raw outputs and provisional review. No tuning to the holdout during delivery cleanup. |
| Medium, intent/completeness, open | Holdout h04 loses the second day; h06 asks unnecessary clarification. A final browser natural-language budget request also failed model validation. | Disclosed as actual limitations; deterministic calculator and typed UI example are validated separately. Do not claim universal natural-language reliability. |
| Medium, deployment scope | No public authentication, distributed queue or multi-process global limiter. | Localhost exposure, per-service lock and independent session state retained; not hardened multi-tenant hosting. |
| Medium, runtime limits | Call budgets bound attempts, not elapsed time. Reasoning verification dominates latency; CPU mode is slow. | 16 shared calls and finite tasks/replans/retries remain. Current benchmark and CPU smoke report actual costs; no response-time requirement invented. |
| Low, maintenance | Active-generation exceptions in Git/image ignore files must change together after an intentional index rebuild. | Manifest/checksum compatibility and exact-byte Git attributes retained. No rebuild in final cleanup. |
| Low, supply chain | Pinned images/lockfile do not certify CVE freedom; apt packages use live repositories. | Retain pins and version census; owner should review advisories before broader deployment. |
| Owner action | Code distribution license and independent semantic sign-off are absent; source is not yet committed/pushed. | Data license is separate. Owner selects code license, reviews exact evidence and publishes only after reviewing eligibility. |

## Reviewed controls and scope decisions

- Main and nested graphs retain typed state, explicit finite routing and request-local
  shared limits. Tests exercise failures, source preservation, cache accounting,
  independent arithmetic, authorized cost removal and state isolation.
- Decimal ranges, explicit units/rates and null unknowns remain independent of LLM
  calculations. Source prices are historical; scoped totals are not whole-trip promises.
- Claims reference valid exact source chunks; numeric/day guards and separate local
  support/relevance checks remain. Documents are untrusted and cannot add arbitrary
  tools or executable code. Literal UI rendering/validated URLs and explicit telemetry
  suppression are retained. Private reasoning is never persisted.
- Shared resources initialize outside nodes; UI session state consumes submissions
  once. Backend/AppTest and real browser rerender checks substantiate this behavior.
- CLI dispatch, LangGraph registration, Streamlit resources and deployment are dynamic
  entry points, not dead modules. All direct dependencies have active uses. No
  demonstrated deprecated call or unused production module justified removal.
- Graph-building functions are long because they register five explicit node closures;
  arithmetic, contracts, prompts, planning, grounding and accounting already have
  separate modules. A broad rewrite would increase regression risk without a concrete
  delivery benefit. No new wrapper/abstraction or runtime refactor was introduced.
- Final edits affect tests, docs and review tooling only. Runtime source and all four
  recorded configuration hashes must match the quality-final run before reuse.

The owner's verified assessment summary is mapped in [traceability](REQUIREMENTS_TRACEABILITY.md).
The private assessment PDF was not inspected or copied into this deliverable.
