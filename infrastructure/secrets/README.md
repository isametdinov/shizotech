# JWT keys

Run `sh scripts/generate-jwt-keys.sh` from the repository root to create:

- `jwt_private_key.pem` — used only by the Identity service to sign tokens.
- `jwt_public_key.pem` — mounted into every service for signature verification.

The directory is mounted read-only at `/run/secrets`. If the files are absent,
each service falls back to the shared `JWT_SIGNING_KEY` (HS256), so local
development and tests still work. Key files are ignored by Git.

For a real deployment, use Docker secrets or a managed secret store and mount
the private key only into the Identity service; the directory mount used for
local Compose exposes both files to all containers.
