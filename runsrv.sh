#!/bin/bash
# throwaway test server on 127.0.0.1:5055 using database cfui
cd "$(dirname "$0")"
pkill -f "import app"; sleep 1
/usr/lib/postgresql/16/bin/psql -h /tmp -p 5433 -U pgtest -d postgres -qc "DROP DATABASE IF EXISTS cfui" -c "CREATE DATABASE cfui"
DB_HOST=/tmp DB_PORT=5433 DB_USER=pgtest DB_NAME=cfui nohup python3 -c "
import app
from waitress import serve
serve(app.app, host='127.0.0.1', port=5055)" > /tmp/srv.log 2>&1 &
sleep 3
