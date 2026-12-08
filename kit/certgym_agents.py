"""Harbor agents that run a gym's scripted policies inside a trial.

These stand in for a model so the whole pipeline can be exercised without an
API key. Use them with Harbor's custom agent import path, for example:

    PYTHONPATH=kit uvx harbor run -p <task> -a certgym_agents:HastyPolicy

The agent uploads the gym's policy script, reads the milestone from the
instruction, and connects to the MCP gym the task declares.
"""

import os
import re
import shlex
from pathlib import Path

from harbor.agents.base import BaseAgent
from harbor.agents.capabilities import AgentCapabilities
from harbor.agents.installed.base import NonZeroAgentExitCodeError

REPO = Path(__file__).resolve().parents[1]


class _ScriptedPolicy(BaseAgent):
    capabilities = AgentCapabilities(mcp_servers=True)
    POLICY = "careful"

    @classmethod
    def name(cls) -> str:
        return f"certgym-{cls.POLICY}"

    def version(self) -> str:
        return "1.0.0"

    async def setup(self, environment) -> None:
        gym = os.environ.get("CERTGYM_GYM", "saa-c03-workload-credentials")
        await environment.upload_dir(source_dir=REPO / "gyms" / gym / "solutions", target_dir="/policy")

    def _connection(self):
        server = next((s for s in self.mcp_servers if s.name == "certification-gym"), None)
        if server is None:
            raise RuntimeError("the task does not declare a certification-gym MCP server")
        if server.transport == "stdio":
            return "stdio", server.args[0]
        return "http", server.url

    async def run(self, instruction, environment, context) -> None:
        match = re.search(r"Milestone ID:\s*(\S+)", instruction)
        milestone = match.group(1) if match else "all"
        transport, server = self._connection()
        command = (f"python3 /policy/oracle.py --milestone {shlex.quote(milestone)} --policy {self.POLICY} "
                   f"--transport {transport} --server {shlex.quote(server)} > /logs/agent/policy.txt 2>&1")
        result = await environment.exec(command=command, timeout_sec=900)
        if result.return_code != 0:
            raise NonZeroAgentExitCodeError(f"{self.POLICY} policy exited with code {result.return_code}")


class CarefulPolicy(_ScriptedPolicy):
    POLICY = "careful"


class HastyPolicy(_ScriptedPolicy):
    POLICY = "hasty"


class CarelessPolicy(_ScriptedPolicy):
    POLICY = "careless"
