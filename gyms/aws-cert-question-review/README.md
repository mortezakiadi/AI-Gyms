# Synthetic AWS certification-content review gym

This public example demonstrates a small MCP-based reinforcement-learning environment for an AWS training and certification workflow.

The content is entirely synthetic. It does not contain or imitate confidential AWS Certification exam material. The single technical claim is grounded in public AWS IAM documentation.

## The stack

- The **MCP gym** owns the draft question, editorial rules, learner feedback, approved public source, state, and tool-call audit trail.
- **Harbor** starts the isolated containers, gives the agent access to the MCP service, runs the attempt, and calculates the reward.
- **HarborRL** can consume Harbor trajectories and rewards to compare attempts and prepare training batches.

## What the task teaches

The draft incorrectly recommends putting a long-term access key in a machine image. The agent must inspect all available evidence, identify the error, choose the IAM-role answer, explain temporary credentials in plain language, cite the supplied source, and submit the review through MCP.

## Reward

The deterministic verifier checks the complete MCP tool sequence, revision decision, correct option, source URL, beginner explanation, and revised question stem. Tool use, technical correctness, and source grounding are hard gates.

## Run with Harbor

Docker must be running. Use Harbor's Oracle agent first to prove the task and verifier agree. A model-backed agent can then attempt the same task.

## Public sources

- Harbor MCP recipe: https://github.com/harbor-framework/harbor-cookbook/tree/main/harbor_cookbook/recipes/mcp-tools
- AWS IAM guidance: https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_switch-role-ec2.html
