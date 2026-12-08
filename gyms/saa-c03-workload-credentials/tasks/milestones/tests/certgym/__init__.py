"""certgym: a small public kit for building certification-content MCP gyms.

The kit has four parts:

* runtime  - loads a gym's synthetic data, keeps state and an audit trail, and
             exposes a standard set of MCP tools.
* rubric   - weighted rubric categories with hard gates, written out in the
             reward format Harbor reads.
* judge    - a deterministic plain-language reviewer used by rubrics.
* build    - validates a gym and packages it as runnable Harbor tasks.
"""

__version__ = "0.1.0"
