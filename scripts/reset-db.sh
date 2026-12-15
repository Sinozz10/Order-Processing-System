#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

if [[ -f "$ROOT_DIR/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$ROOT_DIR/.env"
  set +a
fi

DB_NAME="${DB_NAME:-order_processing}"
DB_USER="${DB_USER:-bookstore_user}"
DB_PASSWORD="${DB_PASSWORD:-bookstore_dev_password}"
DB_ROOT_PASSWORD="${DB_ROOT_PASSWORD:-root_dev_password}"

SQL_FILES=(
  "$ROOT_DIR/database/schema.sql"
  "$ROOT_DIR/database/triggers.sql"
  "$ROOT_DIR/database/seed.sql"
)

run_mysql() {
  if docker compose -f "$ROOT_DIR/docker-compose.yml" ps --status running --services 2>/dev/null | grep -qx "db"; then
    docker compose -f "$ROOT_DIR/docker-compose.yml" exec -T -e MYSQL_PWD="$DB_ROOT_PASSWORD" db mysql -uroot "$@"
  elif command -v mysql >/dev/null 2>&1; then
    sudo mysql "$@"
  else
    echo "Error: Neither Docker service 'db' is running nor local 'mysql' is installed." >&2
    echo "Start the database container first: docker compose up -d db" >&2
    exit 1
  fi
}

echo "Resetting database '$DB_NAME'..."
run_mysql -e "
  DROP DATABASE IF EXISTS \`$DB_NAME\`;
  CREATE DATABASE \`$DB_NAME\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
  CREATE USER IF NOT EXISTS '$DB_USER'@'%' IDENTIFIED BY '$DB_PASSWORD';
  GRANT ALL PRIVILEGES ON \`$DB_NAME\`.* TO '$DB_USER'@'%';
  FLUSH PRIVILEGES;
"

for f in "${SQL_FILES[@]}"; do
  echo "Running $(basename "$f")..."
  run_mysql "$DB_NAME" < "$f"
done

echo "Done! Database '$DB_NAME' reset and seeded cleanly."
