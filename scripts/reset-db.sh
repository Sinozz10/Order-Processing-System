#!/usr/bin/env bash
set -e
sudo mysql -e "DROP DATABASE IF EXISTS order_processing; CREATE DATABASE order_processing CHARACTER SET utf8mb4;"
for f in db/*.sql; do
  echo "Running $f"
  sudo mysql order_processing < "$f"
done