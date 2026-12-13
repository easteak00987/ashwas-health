# Ashwas privacy and database operations

## Scope

The hosted demo uses PostgreSQL in the private ashwas schema. Only fictional data belongs in sandbox mode. Sandbox OTPs, simulated phones, the shared clinical queue and time controls are designed for demonstrations. Separate browser cookies scope simulation inbox reads, trace reads and quick approvals. This does not isolate all shared phone state or make a sandbox suitable for patient care. Never expose the sandbox as a real patient portal. Ordinary SMS can be read by the carrier. No Applink transport or payload changes are part of this release.

Approved doctors share the triage queue. Once a case has a review, only its reviewing doctor and admins can read it through the case endpoints. Family access is limited to enrolled relatives. Authorized case and patient detail reads record the account ID. List views are not individually audited. SMS and USSD audit summaries omit bodies and destination numbers. Pattern-based masking cannot reliably recognize every name.

## Key custody and deployment

PostgreSQL requires ASHWAS_FIELD_KEY. Generate a 64-byte cryptographically random value once, base64 encode it, and provision the same value to migrations, API, worker and evaluation jobs through a protected secret manager. The local setup loads .env.privacy, excluded from Git and Docker. Preserve a protected recovery copy separately from the database. Replacing or losing this key makes existing fields unreadable. Rotation requires decrypting with the old key and re-encrypting with a new key in a controlled migration.

Protected columns use AES-SIV bound to the model and field. Ordinary values have random nonces. Searchable phone and session identifiers use deterministic encryption to preserve equality queries and uniqueness, so repeats within a column remain visible. Names, case SMS, extraction JSON, replies, monitoring values, test results, prescription text and audit details are among the protected fields. Codes, status, timestamps, relationships and other routing metadata remain readable. Local SQLite is for synthetic testing only and does not apply field encryption. Historical backups may contain plaintext.

For the Supabase sandbox, leave DATABASE_URL unset and set ASHWAS_USE_SUPABASE=true. Supply DB_HOST, DB_USER and DB_PASSWORD in .env.supabase.runtime for the restricted ashwas_app role, using the project-qualified username. The role needs the ashwas search path. Keep the separate .env.supabase administrator credentials out of the runtime deployment. The checked-in supabase-ca.crt is the public CA certificate. Use verified TLS for other hosted connections too. The local HTTP ports are for loopback use only.

## Migration and retention

Stop writers, protect a backup, and run Alembic with a schema-owner connection scoped to the intended private schema. Do not run migrations under the restricted runtime login. The privacy revision converts existing PostgreSQL records in one transaction. Verify readback before restarting writers. Recovery requires restoring the pre-migration snapshot and compatible code. Do not reset a hosted database. A new SQLite sandbox builds its tables at startup. Back up older SQLite files before upgrading them.

The reminder worker removes expired sessions, expired sign-in codes after a one-hour buffer and sandbox outbox items after 24 hours. It does not automatically delete clinical records. Review clinical retention, key management, legal obligations and data processing agreements before any real deployment.
