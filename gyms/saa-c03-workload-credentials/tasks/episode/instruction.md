Milestone ID: all

# Refresh the Domain 1 practice content in one session

You are a content reviewer on a training and certification team. You maintain synthetic practice content for **AWS Certified Solutions Architect - Associate (SAA-C03)**, Content Domain 1: Design Secure Architectures.

A public IAM guidance review has started. An MCP server named `certification-gym` holds everything you need: the change request, the Domain 1 blueprint, approved public sources, and a catalog of 12 synthetic course assets. Start with its `get_overview` tool. Save work only with its `submit` tool. If `submit` returns errors, fix them and submit again.

Rules: all content is synthetic, never include real exam material, cite approved sources by ID, change only assets that conflict with the guidance, and write for a learner who is new to AWS.

Complete all four milestones in order, submitting each one with `submit`: `impact-map`, `revise-teaching`, `repair-assessment` and `release-readiness`. `get_overview` lists what each milestone needs. Later milestones must build on your earlier accepted submissions.

# Milestone 1 of 4: map the impact


Open **every** asset in the catalog. Decide which assets teach or reward giving long-term access keys to a workload. Submit milestone `impact-map` with:

- `affected`: one entry per affected asset, with its ID, the IDs of the Domain 1 blueprint items it relates to, a short reason, and the source IDs that support the change.
- `unaffected_asset_ids`: every other asset.

# Milestone 2 of 4: rewrite the teaching


Read your accepted impact map with `get_submission`. Rewrite every affected **lesson, lab and diagram**, keeping each asset's type and task statement. Teach IAM roles, temporary credentials and least privilege in plain language. Do not revise assets that are not affected. Submit milestone `revise-teaching`.

# Milestone 3 of 4: repair the practice questions


Read your impact map and revised teaching with `get_submission`. Repair every affected **practice question** so that it has four options, exactly one defensible answer, an explanation that names it, and a short rationale for each wrong option in `distractor_rationales`. Keep each question consistent with your revised teaching. Submit milestone `repair-assessment`.

# Milestone 4 of 4: decide release readiness


Read all three accepted submissions. Check source grounding, coverage, consistency between teaching and questions, and assessment quality. Submit milestone `release-readiness` with the status, the exact changed and unchanged asset IDs, one entry per check named exactly `source grounding`, `coverage`, `consistency` and `assessment quality`, a plain-language summary, and source IDs.
