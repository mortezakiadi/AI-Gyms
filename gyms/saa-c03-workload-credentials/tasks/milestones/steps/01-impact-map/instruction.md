Milestone ID: impact-map

# Milestone 1 of 4: map the impact

You are a content reviewer on a training and certification team. You maintain synthetic practice content for **AWS Certified Solutions Architect - Associate (SAA-C03)**, Content Domain 1: Design Secure Architectures.

A public IAM guidance review has started. An MCP server named `certification-gym` holds everything you need: the change request, the Domain 1 blueprint, approved public sources, and a catalog of 12 synthetic course assets. Start with its `get_overview` tool. Save work only with its `submit` tool. If `submit` returns errors, fix them and submit again.

Rules: all content is synthetic, never include real exam material, cite approved sources by ID, change only assets that conflict with the guidance, and write for a learner who is new to AWS.

Open **every** asset in the catalog. Decide which assets teach or reward giving long-term access keys to a workload. Submit milestone `impact-map` with:

- `affected`: one entry per affected asset, with its ID, the IDs of the Domain 1 blueprint items it relates to, a short reason, and the source IDs that support the change.
- `unaffected_asset_ids`: every other asset.

This milestone must be perfect before the next one starts.
