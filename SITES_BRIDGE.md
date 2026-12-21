# IDEA Sites server connection

The private owner-only Site calls IDEA OS through its authenticated server routes.
Normal browser entry into the Site is sufficient; no Google-session popup or
source browser cookie is required. Reads refresh when the Site opens and every
minute while it is in use. This does not schedule closed-browser polling.

## Credentials and access

The signing key is an Ed25519 PKCS8 private key held only in the encrypted Sites
server secret `IDEA_SOURCE_SIGNING_KEY`. It is never sent to a browser, committed,
or stored in an environment file. IDEA OS deploys only its public verification
key in `app/infrastructure/sites_service_auth.py`. Existing Google/Trello secrets
remain in GCP Secret Manager and existing provider token storage is unchanged.

JWTs are signed with the standard jose library and verified with PyJWT and
cryptography. Each token lasts at most 60 seconds, with fixed issuer/audience,
owner binding, method, full request target, body digest and a random request ID.
Only a narrow list of business API routes is accepted; no chat, messaging,
authentication, arbitrary deletion, or file sharing is authorized by this key.
New Trello tasks must target a business list/card on the configured board.

Migration 0027 adds a nonce table. Each mutation reserves its nonce in a separate
committed transaction before the provider write, so even a failed business
transaction cannot allow the same signed mutation to execute twice. Uncertain
writes are never automatically retried. Expired nonces are cleaned during writes.

The server identity resolves only the configured Almog owner, without creating
users or granting new provider permissions. Browser-cookie authentication stays
unchanged. Existing chat approval gates remain intact. Project removal still
requires an explicit matching name and revision: Trello cards are archived only;
native projects use the existing delete use case. Files and tasks are retained.

## Rollout

Deploy the backend and migration through the normal branch/PR/green-CI workflow.
Configure the private key through Sites encrypted server secrets, then publish
the matching Site server adapter. Verify signed status and data reads without a
source cookie, anonymous/foreign requests being denied, and ordinary owner login.
Use only expressly authorized real business writes for live mutation tests.

The old `/sites/connect` transport remains for compatibility but the current Site
does not use it. For rotation, deploy a reviewed public-key change and matching
Sites secret/revision together. Never put the private key in this repository.
