#!/bin/sh
set -eu

create_service_database() {
  db_name="$1"
  db_user="$2"
  db_password="$3"

  psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
    --set=db_name="$db_name" --set=db_user="$db_user" --set=db_password="$db_password" <<'SQL'
SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', :'db_user', :'db_password')
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = :'db_user')\gexec
SELECT format('CREATE DATABASE %I OWNER %I', :'db_name', :'db_user')
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = :'db_name')\gexec
SQL
}

create_service_database "$IDENTITY_DB_NAME" "$IDENTITY_DB_USER" "$IDENTITY_DB_PASSWORD"
create_service_database "$EVENT_DB_NAME" "$EVENT_DB_USER" "$EVENT_DB_PASSWORD"
create_service_database "$INVENTORY_DB_NAME" "$INVENTORY_DB_USER" "$INVENTORY_DB_PASSWORD"
create_service_database "$BOOKING_DB_NAME" "$BOOKING_DB_USER" "$BOOKING_DB_PASSWORD"
create_service_database "$PAYMENT_DB_NAME" "$PAYMENT_DB_USER" "$PAYMENT_DB_PASSWORD"
create_service_database "$TICKET_DB_NAME" "$TICKET_DB_USER" "$TICKET_DB_PASSWORD"

# Least privilege: the default PUBLIC grant lets any role connect to any
# database. Revoke it, then allow only the owning service role to connect to
# its own database. Table privileges are already limited to the owner.
hardening_sql=""
add_database() {
  db_name="$1"
  db_user="$2"
  hardening_sql="${hardening_sql}REVOKE CONNECT ON DATABASE \"${db_name}\" FROM PUBLIC; GRANT CONNECT ON DATABASE \"${db_name}\" TO \"${db_user}\";"
}

add_database "$IDENTITY_DB_NAME" "$IDENTITY_DB_USER"
add_database "$EVENT_DB_NAME" "$EVENT_DB_USER"
add_database "$INVENTORY_DB_NAME" "$INVENTORY_DB_USER"
add_database "$BOOKING_DB_NAME" "$BOOKING_DB_USER"
add_database "$PAYMENT_DB_NAME" "$PAYMENT_DB_USER"
add_database "$TICKET_DB_NAME" "$TICKET_DB_USER"

psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -v ON_ERROR_STOP=0 <<SQL
$hardening_sql
SQL
