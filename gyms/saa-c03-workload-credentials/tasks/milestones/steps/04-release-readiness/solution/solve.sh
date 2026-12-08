#!/bin/sh
set -eu
python3 /solution/oracle.py --milestone release-readiness --policy careful --transport http --server http://mcp-server:8000/mcp
