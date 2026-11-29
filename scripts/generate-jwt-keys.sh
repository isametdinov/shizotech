#!/bin/sh
set -eu

ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
SECRETS_DIR="$ROOT_DIR/infrastructure/secrets"
PRIVATE_KEY="$SECRETS_DIR/jwt_private_key.pem"
PUBLIC_KEY="$SECRETS_DIR/jwt_public_key.pem"

mkdir -p "$SECRETS_DIR"

if [ -f "$PRIVATE_KEY" ] || [ -f "$PUBLIC_KEY" ]; then
  echo "A JWT keypair already exists in $SECRETS_DIR; refusing to overwrite it."
  echo "Delete both files deliberately if you intend to rotate every token."
  exit 0
fi

if ! command -v openssl >/dev/null 2>&1; then
  echo "openssl is required to generate the JWT keypair." >&2
  exit 1
fi

umask 077
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out "$PRIVATE_KEY"
openssl rsa -pubout -in "$PRIVATE_KEY" -out "$PUBLIC_KEY"
chmod 644 "$PUBLIC_KEY"

echo "Created:"
echo "  $PRIVATE_KEY (Identity only)"
echo "  $PUBLIC_KEY  (verification key)"
echo "Restart the stack so services pick up RS256 signing."
