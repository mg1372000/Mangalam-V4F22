#!/bin/bash
cd "$(dirname "$0")"
/usr/lib/postgresql/16/bin/psql -h /tmp -p 5433 -U pgtest -d postgres -qc "DROP DATABASE IF EXISTS p2t" -c "CREATE DATABASE p2t" 
python3 test_p2.py
