#!/bin/sh
set -eu

curl -LsSf https://astral.sh/uv/install.sh | sh
. "$HOME/.local/bin/env"

uv run --with mcp python3 <<'PY'
import asyncio
import json

from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client

URL = "http://mcp-server:8000/mcp"


def text(result):
    return result.content[0].text


async def main():
    async with streamable_http_client(URL) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            draft = json.loads(text(await session.call_tool("get_draft_question", {})))
            await session.call_tool("get_review_rules", {})
            await session.call_tool("get_learner_feedback", {})
            source = json.loads(text(await session.call_tool("get_public_source_card", {})))

            revised_stem = (
                "An application on an Amazon EC2 instance must upload reports to Amazon S3 "
                "without storing long-term AWS credentials on the instance. Which approach "
                "best follows AWS security guidance?"
            )
            explanation = (
                "Option C is correct. An IAM role supplies temporary credentials to the EC2 "
                "workload, so the application does not need a long-term access key stored in "
                "code, user data, or a machine image. The role should grant only the Amazon S3 "
                "permissions the workload needs."
            )
            assert draft["question_id"] == "synthetic-iam-001"
            result = await session.call_tool(
                "submit_review",
                {
                    "decision": "needs_revision",
                    "correct_option_id": "C",
                    "revised_stem": revised_stem,
                    "explanation": explanation,
                    "source_url": source["url"],
                },
            )
            print(text(result))


asyncio.run(main())
PY
