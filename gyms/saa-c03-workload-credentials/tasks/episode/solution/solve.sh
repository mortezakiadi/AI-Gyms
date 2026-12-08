#!/bin/sh
set -eu
python3 /solution/oracle.py --milestone all --policy careful --transport stdio --server /opt/certgym/server.py
