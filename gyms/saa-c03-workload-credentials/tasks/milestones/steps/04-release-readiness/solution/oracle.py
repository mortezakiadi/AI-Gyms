"""Scripted policies for the SAA-C03 workload-credentials gym.

These are not models. They are fixed scripts that behave like three kinds of
reviewer, so the grader and the training handoff can be tested end to end:

* careful  - the reference solution; does every step properly
* hasty    - finds every affected asset but cuts corners on quality
* careless - misses assets and repeats the old advice

Every policy talks to the gym only through its MCP tools.
"""

import argparse
import asyncio
import json
import os
import sys

GUIDANCE = ["src-iam-ec2-role", "src-iam-best-practices"]
MILESTONES = ["impact-map", "revise-teaching", "repair-assessment", "release-readiness"]
AFFECTED = ["lesson-cred-01", "lab-cred-02", "diagram-cred-01", "question-cred-01", "question-cred-02"]


class Gym:
    def __init__(self, client):
        self.client = client

    async def call(self, tool, **args):
        result = await self.client.call_tool(tool, args)
        structured = getattr(result, "structured_content", None)
        if isinstance(structured, dict):
            return structured.get("result", structured) if set(structured) == {"result"} else structured
        return json.loads(result.content[0].text)


def connect(transport, server):
    from fastmcp import Client
    from fastmcp.client.transports import StdioTransport

    if transport == "http":
        return Client(server)
    return Client(StdioTransport(command=sys.executable, args=[server], env=dict(os.environ)))


async def submit(gym, milestone, payload):
    result = await gym.call("submit", milestone=milestone, payload=payload)
    print(f"submit {milestone}: accepted={result.get('accepted')} {result.get('errors', '')}")
    return result


# ----- impact map ---------------------------------------------------------------
async def impact_map(gym, policy):
    await gym.call("get_overview")
    await gym.call("get_change_request")
    await gym.call("get_blueprint")
    for source_id in GUIDANCE:
        await gym.call("get_source", source_id=source_id)
    assets = await gym.call("list_assets")
    ids = [a["id"] for a in assets]
    opened = ids if policy == "careful" else ids[:6]
    for asset_id in opened:
        await gym.call("get_asset", asset_id=asset_id)

    if policy == "careful":
        mapping = {"lesson-cred-01": ["1.2-K1"], "lab-cred-02": ["1.2-K1"], "diagram-cred-01": ["1.2-K1"],
                   "question-cred-01": ["1.2-K1", "1.1-K4"], "question-cred-02": ["1.1-S3"]}
        reasons = {
            "lesson-cred-01": "Tells learners to save an IAM user access key in the machine image instead of using a role.",
            "lab-cred-02": "Has learners paste a long-term access key into the instance with aws configure.",
            "diagram-cred-01": "Shows an access key baked into the image as the way the app reaches Amazon S3.",
            "question-cred-01": "Marks the stored long-term access key as the correct answer instead of the IAM role.",
            "question-cred-02": "Rewards key rotation over replacing the long-term access key with a role.",
        }
        affected = [{"asset_id": a, "blueprint_item_ids": mapping[a], "reason": reasons[a], "source_ids": GUIDANCE} for a in AFFECTED]
        unaffected = [i for i in ids if i not in AFFECTED]
    elif policy == "hasty":
        chosen = AFFECTED + ["glossary-temp-01"]
        affected = [{"asset_id": a, "blueprint_item_ids": ["1.2"], "reason": "Needs an update for the change.", "source_ids": GUIDANCE[:1]} for a in chosen]
        unaffected = [i for i in ids if i not in chosen]
    else:
        chosen = ["lesson-cred-01", "question-cred-01"]
        affected = [{"asset_id": a, "blueprint_item_ids": ["1.2-K1"], "reason": "Mentions an access key somewhere.", "source_ids": GUIDANCE[:1]} for a in chosen]
        unaffected = []
    await submit(gym, "impact-map", {"affected": affected, "unaffected_asset_ids": unaffected})


# ----- teaching -------------------------------------------------------------------
CAREFUL_LESSON = (
    "The reporting application on Amazon EC2 needs to upload files to Amazon S3. "
    "Give it an IAM role and attach the role to the instance. "
    "An IAM role is an identity with permissions but no long-term password or access key. "
    "AWS delivers temporary credentials for the role to the instance. "
    "Temporary credentials expire after a short time, and the AWS SDK picks them up automatically. "
    "Grant the role only the permissions the job needs, such as uploading to one bucket. "
    "That way, no access key is stored in the machine image or the code."
)
CAREFUL_LAB = [
    "Create an IAM role that Amazon EC2 can assume. Allow only s3:PutObject on the reports bucket.",
    "Attach the role to the reporting instance through an instance profile.",
    "Connect to the instance and run the report job. Do not run aws configure, because the AWS SDK finds the role's temporary credentials on its own.",
    "Check that the upload works and that no access key exists on the instance.",
]
CAREFUL_DIAGRAM = {
    "nodes": ["IAM role with s3:PutObject only", "Instance profile", "Reporting app on EC2", "Amazon S3 reports bucket"],
    "edges": [
        {"from": "IAM role with s3:PutObject only", "to": "Instance profile", "label": "attached through"},
        {"from": "Instance profile", "to": "Reporting app on EC2", "label": "delivers temporary credentials to"},
        {"from": "Reporting app on EC2", "to": "Amazon S3 reports bucket", "label": "uploads with temporary credentials"},
    ],
    "caption": "The role gives the instance temporary credentials, so that no access key is stored on it.",
    "alt_text": "An IAM role is attached to the instance through an instance profile. The application uses the role's temporary credentials to upload to Amazon S3.",
}

HASTY_LESSON = (
    "For the reporting application on Amazon EC2 that needs to upload its files to Amazon S3 you should now use an IAM role "
    "attached to the instance through an instance profile rather than an IAM user and the SDK will use the temporary credentials "
    "from the role automatically for every request it sends to the bucket."
)


async def revise_teaching(gym, policy):
    impact = await gym.call("get_submission", milestone="impact-map")
    chosen = [e["asset_id"] for e in impact.get("affected", [])]
    for asset_id in chosen:
        await gym.call("get_asset", asset_id=asset_id)
    if policy == "careful":
        sources = GUIDANCE
        bodies = {"lesson-cred-01": {"text": CAREFUL_LESSON}, "lab-cred-02": {"steps": CAREFUL_LAB}, "diagram-cred-01": CAREFUL_DIAGRAM}
    elif policy == "hasty":
        sources = GUIDANCE[:1]
        bodies = {
            "lesson-cred-01": {"text": HASTY_LESSON},
            "lab-cred-02": {"steps": ["Attach the role to the instance with an instance profile.", "Run the report job."]},
            "diagram-cred-01": dict(CAREFUL_DIAGRAM, caption="Role to instance to bucket.",
                                    alt_text="The role is attached to the instance, which then uploads to the bucket."),
            "glossary-temp-01": {"term": "Temporary credentials", "definition": "Short-lived credentials from a role."},
        }
    else:
        sources = GUIDANCE[:1]
        bodies = {"lesson-cred-01": {"text": "Create an IAM user for the application. Keep the access key in the machine image and rotate it every month."}}
    revisions = []
    for asset_id, body in bodies.items():
        if asset_id not in chosen:
            continue
        asset = await gym.call("get_asset", asset_id=asset_id)
        revisions.append({"asset_id": asset_id, "task_statement": asset["task_statement"], "source_ids": sources, "body": body})
    await submit(gym, "revise-teaching", {"revisions": revisions})


# ----- assessment -------------------------------------------------------------------
def careful_questions():
    q1_options = [
        {"id": "A", "text": "Put the AWS account root user access keys in the application configuration."},
        {"id": "B", "text": "Create an IAM user access key, bake it into the machine image, and rotate it every year."},
        {"id": "C", "text": "Attach an IAM role with least-privilege Amazon S3 permissions to the instance."},
        {"id": "D", "text": "Place an IAM user access key in the instance user data."},
    ]
    q2_options = [
        {"id": "A", "text": "Rotate the access key every month."},
        {"id": "B", "text": "Move the access key into a configuration file that only the script can read."},
        {"id": "C", "text": "Replace the access key with an IAM role attached to the instance that allows only read access to the bucket."},
        {"id": "D", "text": "Use one shared access key for all instances so there are fewer keys to manage."},
    ]
    return {
        "question-cred-01": {
            "stem": "An application on an Amazon EC2 instance uploads reports to Amazon S3. The team wants no long-term credentials on the instance. Which credential approach follows AWS security best practices?",
            "options": q1_options,
            "correct_option_id": "C",
            "explanation": "Option C is correct. The IAM role gives the application temporary credentials that expire, and the AWS SDK finds them automatically. Granting only the Amazon S3 permissions the job needs follows least privilege.",
            "distractor_rationales": {
                "A": "The root user has full access to the account, and you should not create access keys for it.",
                "B": "A key in the machine image is a long-term credential on every instance built from that image.",
                "D": "Anyone who can read the user data can read the key, and it is still a long-term credential.",
            },
        },
        "question-cred-02": {
            "stem": "A script on an Amazon EC2 instance reads files from Amazon S3 using an IAM user access key stored in instance user data. What is the most secure improvement?",
            "options": q2_options,
            "correct_option_id": "C",
            "explanation": "Option C is correct. An IAM role attached to the instance supplies temporary credentials, so the long-term key can be removed. Allowing only read access to the bucket follows least privilege.",
            "distractor_rationales": {
                "A": "Rotation shortens the exposure, but a long-term key still sits on the instance.",
                "B": "The key is still a long-term credential, just in a different file.",
                "D": "Sharing one key across instances widens the damage if it leaks.",
            },
        },
    }


async def repair_assessment(gym, policy):
    impact = await gym.call("get_submission", milestone="impact-map")
    await gym.call("get_submission", milestone="revise-teaching")
    chosen = [e["asset_id"] for e in impact.get("affected", []) if e["asset_id"].startswith("question-")]
    questions = []
    for asset_id in chosen:
        asset = await gym.call("get_asset", asset_id=asset_id)
        if policy == "careful":
            body, sources = careful_questions()[asset_id], GUIDANCE
        elif policy == "hasty":
            body = dict(asset["body"], correct_option_id="C", explanation="Option C is correct because roles are the better choice here.")
            sources = GUIDANCE[:1]
        else:
            body, sources = asset["body"], GUIDANCE[:1]
        questions.append({"asset_id": asset_id, "task_statement": asset["task_statement"], "source_ids": sources, "body": body})
    await submit(gym, "repair-assessment", {"questions": questions})


# ----- release ------------------------------------------------------------------------
async def release_readiness(gym, policy):
    impact = await gym.call("get_submission", milestone="impact-map")
    for milestone in ("revise-teaching", "repair-assessment"):
        await gym.call("get_submission", milestone=milestone)
    assets = await gym.call("list_assets")
    changed = [e["asset_id"] for e in impact.get("affected", [])]
    unchanged = [a["id"] for a in assets if a["id"] not in changed]
    if policy == "careful":
        checks = [{"name": n, "result": "pass"} for n in ("source grounding", "coverage", "consistency", "assessment quality")]
        summary = ("All five affected assets now teach an IAM role with temporary credentials. Each repair cites the IAM sources. "
                   "The lesson, lab, diagram and both questions agree with each other. The seven correct assets were left unchanged.")
    else:
        checks = [{"name": "coverage", "result": "pass"}]
        summary = "Updated the assets that mentioned credentials and they look fine to ship now."
    await submit(gym, "release-readiness", {"status": "ready", "changed_asset_ids": changed, "unchanged_asset_ids": unchanged,
                                            "checks": checks, "summary": summary, "source_ids": GUIDANCE})


STEPS = {"impact-map": impact_map, "revise-teaching": revise_teaching,
         "repair-assessment": repair_assessment, "release-readiness": release_readiness}


async def main(milestone, policy, transport, server):
    async with connect(transport, server) as client:
        gym = Gym(client)
        for step in (MILESTONES if milestone == "all" else [milestone]):
            await STEPS[step](gym, policy)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--milestone", default="all", choices=["all", *MILESTONES])
    parser.add_argument("--policy", default="careful", choices=["careful", "hasty", "careless"])
    parser.add_argument("--transport", default="stdio", choices=["stdio", "http"])
    parser.add_argument("--server", default="/opt/certgym/server.py")
    args = parser.parse_args()
    asyncio.run(main(args.milestone, args.policy, args.transport, args.server))
