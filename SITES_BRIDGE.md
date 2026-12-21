# IDEA Sites owner-session bridge

This is the first part of the integration, not a claim that production sync is live.
The Sites frontend still needs its matching adapter and a verified rollout.

The configured Sites origin opens `/sites/connect` in a window after an explicit
owner click. That page authenticates through the existing Google owner session.
All API calls stay on the IDEA OS origin with HttpOnly cookies. No Trello or Google
credential is sent to Sites or stored in frontend source or environment variables.

The channel checks the exact opener window, exact Sites origin and a random
per-connection session ID. Reads/writes use an explicit route allowlist, not an
arbitrary fetch proxy. Redirects, auth/internal/chat/share/message/delete routes
are rejected. Requests have a size bound. Mutation requests are serialized and
request IDs are remembered for the window lifetime so a timeout cannot trigger
an automatic duplicate write. Cross-window messages are not a replacement for
server-side owner authentication, which remains required for every API call.

Trello remains the task authority. This bridge must not create a parallel task
store: native historical `/tasks` records are read-only through the channel;
new tasks use `/trello/tasks`. The route creates either an item on the client's
linked card or a new card in the linked list. No Trello deletion is exposed.

This connection is active only while the owner keeps the bridge window open.
It does not provide background/scheduled sync while both browser windows are
closed. No polling or provider mutations occur until the Sites adapter sends a
permitted request. Production behavior must be verified after both releases.

Currently supported writes follow the existing server API: client create/update,
project create/type/client assignment, calendar create, Drive file create, and
Trello task create/edit and checklist completion. Trello edits verify the
configured board and reject a stale last-activity value with HTTP 409. This is
a best-effort provider revision check, not an atomic compare-and-swap in Trello.
Project-name update and calendar-event update need separate server support
before enabling matching controls in Sites. Do not present those fields as synchronized before that work.

Validation:

```sh
node --check app/interfaces/web/static/sites-bridge.js
node tests/unit/sites_bridge.cjs
pytest -q tests/unit/api/test_sites_bridge.py
```
