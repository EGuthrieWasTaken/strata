# Security review of the hosted instance (`strata host`), third pass

For task 4.6 of `add-hosted-team-deployment`, done on 3 December 2026. It follows two earlier
passes: the one done while the hosted mode was built (in that change's `tasks.md`) and the
second pass of 20 November 2026 (`docs/security-review-hosted.md`). This pass re-reads the whole
hosted surface, and this time drives the real code: the OpenID Connect verifier against real
PyJWT, the SSH host-key handling against a real OpenSSH server, the reverse proxy against a real
Caddy, and the web app against its own ASGI stack.

**It is not an independent review.** The same kind of reviewer — Claude — wrote the code and both
earlier passes. A second set of eyes that did not write the code is still worth having before a
release; this pass does not settle that question, it only narrows what such a review would need to
look at. The task stays open until the maintainer decides.

## Scope

`src/strata/hosted/` (accounts, sessions, invitations, API tokens, memberships, OpenID Connect,
secrets, host keys, the sync loop, the instance store, the audit log), `src/strata/web/hosted.py`
(the gate, sign-in, the project dispatcher, the remote MCP endpoint), `src/strata/web/uploads.py`
(upload staging, reached through the dispatcher), the remote MCP tools in
`src/strata/mcpserver/server.py`, and the deployment files under `docker/hosted/` with the
`Dockerfile`. The review's own screens are in scope only for how the dispatcher authorises them.

The attackers considered, as the task asks: a stranger on the network; a member with a low role
(observer or screener); a lead of one project acting against another project or the instance;
anyone who can push to a project's git remote; and someone with a copy of the instance's database.

Proof-of-concept scripts for every claim below are in the review scratchpad under `poc/` and are
reproducible with the project's own test harness; they are not committed and add no failing tests
to the suite.

## Findings, most serious first

### F1 — High — a pushed `batch.json` reads and imports another project's files

`web/uploads.py` sanitises an uploaded file's name when it **writes** the staging area
(`UploadStaging.stage` → `sanitise_filename`), but not when it **reads** it back
(`UploadStaging.open`):

```python
files = tuple(
    StagedFile(name=f["name"], label=f["label"], size=int(f["size"]),
               path=directory / f["name"])        # f["name"] is trusted verbatim here
    for f in meta["files"]
)
```

`f["name"]` comes from the batch's own `batch.json`. `directory / f["name"]` with a `name` of
`../../../../../<other-project>/derived/pool.tsv` resolves outside the batch directory; an absolute
`name` such as `/etc/passwd` discards the base entirely (pathlib). The only check on the way in is
that the `batch_id` matches `^[A-Za-z0-9_-]{22}$` — a value the attacker chooses.

**Delivery.** The staging area lives inside the review working tree
(`<repo>/.strata/tmp/uploads/<batch_id>/`). `.strata/tmp/` is in the review's `.gitignore`, but
`git add -f` overrides that in the attacker's own clone, so anyone who can push to a project's
remote (attacker model 4 — and a lead of that project, model 3) can commit a crafted `batch.json`
with a chosen `batch_id` and a traversing `name`. The instance's sync loop
(`syncloop.pull_before_read`, run on every non-static GET) fast-forwards it into the instance's
working copy. The one purge that would remove it (`HostedServer.project_state` →
`staging.purge(everything=True)`) runs only when a project's `AppState` is first built and is then
cached, while the dispatcher pulls *before* building state — so any project that has been opened
once (every live project) keeps the pulled batch.

**Impact (reproduced end to end in `poc/poc1_batch_traversal.py`).**

1. An **observer** (read-only) opening the import-review page for the batch makes the instance run
   `pipeline.describe_table` and a dry-run `import_file` on the escaped path, and the page returns
   the **column headers and exact row count** of the targeted file — any supported-extension file
   anywhere the instance process can read, including another project's `derived/pool.tsv` or files
   outside every project.
2. A **lead** who confirms the import turns the other project's rows into **real records in their
   own project** and commits the **raw bytes** under `imports/<id>/raw/`.
3. The observer then reads those records through the ordinary `/p/<project>/records` page. No git
   access is needed for the read half.

A review is confidential between its members; this crosses that boundary with nothing more than
push access to one project and a read-role account on another. There is a secondary denial of
service: `UploadStaging.discard` does `shutil.rmtree` on the batch directory, so a pushed,
git-tracked batch leaves a dirty tree after a discard, and a sync needs a clean tree — the
project's sync loop then wedges until an operator intervenes.

**Fix.** Sanitise (or reject) `f["name"]` in `open()` exactly as `stage()` does, and resolve each
staged path with `Path.resolve()` and confirm it is still inside the batch directory before it is
read. Treating anything under `.strata/tmp/` as data the instance wrote — not data a pull may carry
— would also close the delivery route; so would purging staged batches on pull, not only on first
`AppState` construction.

### F2 — Low — the OIDC state cookie is not `__Host-` prefixed

`web/hosted.py` sets the sign-in session cookie as `__Host-…`, `Secure`, `HttpOnly`,
`SameSite=Strict` — correct. The OIDC flow's browser-binding cookie, though, is set as
`strata_oidc_state` with `Path=/auth/`, `Secure`, `HttpOnly`, `SameSite=Lax` and **no `__Host-`
prefix**. Without the prefix a network attacker or a sibling subdomain (anything that can write a
cookie for the parent domain) can plant a `strata_oidc_state` of their choosing; paired with a
matching `state` in the callback URL this is the classic login-CSRF / forced-sign-in on the OIDC
path, logging the victim's browser into the attacker's identity. The binding check itself
(`hmac.compare_digest(bound, _digest(state))`) is sound; it is the cookie's scope that is weaker
than it should be.

Everything else about the OIDC verifier is correct and was exercised against **real PyJWT** with an
adversarial battery (`poc/poc2_oidc_tokens.py`): a token signed with the wrong key, `alg: none`, an
RSA public key replayed as an HS256 secret, a swapped `kid`, a wrong issuer/audience, an expired
token and a wrong nonce are each rejected; only a correctly signed token with the right claims and
nonce is accepted. One observation, not a flaw: the injected `clock` is used for the flow lifetime
but not passed to `jwt.decode`, which uses wall-clock time with a 60 s leeway — expiry is enforced
against the real clock, which is what you want here.

**Fix.** Make it `__Host-strata_oidc_state` (drop `Path=/auth/`, since `__Host-` requires
`Path=/`), matching the session cookie.

### F3 — Low — API invitations are stored hashed, but the OIDC flow keeps one in clear

The `invitations` table stores only `sha256(token)`, so a copy of the instance database cannot be
replayed as an invitation — the same care taken for sessions and API tokens. But when an invitation
is accepted **through** an identity provider, the raw invitation token is written to
`oidc_flows.invitation` in clear for the duration of the flow (`hosted/store.py` schema;
`hosted/oidc.py` `start`). A database snapshot (attacker model 5) taken while such a flow is pending
— or abandoned — yields a usable invitation token, provided it has not been consumed; with it the
attacker can set the invited account's password or link their own identity to it. The window is
small: the row is deleted at the callback and stale rows are purged on the next `start()`
(`FLOW_LIFETIME`, 10 minutes), and a completed flow marks the invitation used so the leaked copy is
inert. Still, it undercuts, for that window, the protection the hashed `invitations` table exists to
give.

**Fix.** Store `sha256(invitation)` in `oidc_flows` and look it up by hash, as the `invitations`
table already does.

### F4 — Low / defence-in-depth — `--trusted-proxy '*'` trusts a client-controlled position

The shipped `docker/hosted/compose.yaml` runs the instance with `--trusted-proxy '*'`. With `*`,
uvicorn's `ProxyHeadersMiddleware` believes `X-Forwarded-Proto` from any peer and takes the
**left-most** `X-Forwarded-For` entry — the one a remote client controls — as the client address.
`web/hosted._client_of` feeds that into the per-client sign-in lockout and the sign-in log. At the
uvicorn layer (`poc/poc4_trusted_proxy.py`) this lets a client bypass the per-client anti-spraying
limit by rotating the header, pin the lockout onto any address, and satisfy the HTTPS-only gate with
a forged `X-Forwarded-Proto`.

**The shipped deployment is not exploitable**, for two independent reasons I confirmed against a
real Caddy (2.6.2, tested; the pinned `caddy:2.8` only tightens this): the bare `reverse_proxy`
**replaces** a client-supplied `X-Forwarded-For` with the real peer and overrides
`X-Forwarded-Proto` (the backend saw `127.0.0.1` / `http` even when the client forged `9.9.9.9` /
`https`), and the instance port is `expose`d, not published, so no client can reach it directly. The
risk is latent: it turns real if an operator follows the docs and sets `--trusted-proxy` to a proxy
that *appends* rather than replaces `X-Forwarded-For` (nginx's common
`proxy_add_x_forwarded_for`), publishes the port, or adds another container to the compose network.

**Fix.** Prefer trusting the nearest hop and reading the right-most-untrusted `X-Forwarded-For`
entry (uvicorn already does this for a concrete trusted set — just not for `*`); document
`--trusted-proxy <proxy address>` rather than `*`, and note in the compose file that `*` is safe
only behind a proxy that strips client-supplied `X-Forwarded-*`.

### F5 — Informational / hardening — the capability gate reads a path the router does not

`members.required_capability` decides the capability a request needs from the **first segment** of
the project-relative path. For a path containing `..` it reads that literally:
`required_capability("POST", "/screen/../criteria/EXC-01/edit")` returns `screen` (which a screener
has), not `lead` (which a criteria edit needs). This is a gate deciding on a different reading of
the path than the router will use.

It is **not exploitable today** (`poc/poc5_authz_pathconfusion.py`, `poc/poc5b_pathconfusion.py`):
real HTTP clients normalise `../` before sending; the encoded forms (`%2e%2e`, `%2f`) reach the
server and do pass the gate as `screen`, but the inner Starlette/FastAPI router matches the literal
path and returns 404 — it never collapses `..` onto the criteria handler, and a raw ASGI request
with a literal `..` 404s too. The criteria version is unchanged in every attempt. The coupling is
fragile, though: a future router or middleware that normalised `..`, or a new catch-all route,
would turn this into a privilege escalation.

**Fix.** Normalise the path in `required_capability` — reject or collapse `.`, `..` and empty
segments — or assert that the segment the gate judged is the segment the matched route used.

## Status of the priority areas the task named

**1. Review screens turning request input into file paths — one real flaw (F1), otherwise sound.**
Besides the upload path above, the project id is validated by `PROJECT_ID_RE`
(`^[a-z0-9][a-z0-9-]{0,63}$`) before it is ever joined to a path, and the dispatcher builds the
repo root from the stored project, not the URL. The `batch_id` is pattern-checked. The one gap is
the staged file **name**, read unsanitised in `open()`.

**2. OIDC against a real provider — sound, with F2.** Verified against real PyJWT as above; the
only issue is the state cookie's missing `__Host-` prefix.

**3. SSH host keys against real OpenSSH — sound.** Driven against a real OpenSSH 9.6p1 server with
two host-key sets (`poc/ssh_tofu_test.sh`): trust-on-first-use records and then accepts the same
key; a **changed** key is refused; a host known for one key type that later presents **only another
type fails closed** (the specific worry from the last pass — OpenSSH 9.6 does not silently
`accept-new` the new type); and pinned mode believes only the pinned key, with
`GlobalKnownHostsFile=/dev/null` keeping a system `known_hosts` from sneaking trust in. A malformed
`[host:port]:path` remote parses the host oddly but fails closed — a clearer error at project-add
time would help, no security impact.

**4. Deployment files — solid, see F4 and two nits.** Non-root (`USER 10001:10001`), digest-pinned
base, TLS and HSTS at Caddy, the instance port not published, a strong CSP with no `unsafe-inline`,
and the instance key read and `.strip()`ed so the documented key-gen newline is harmless. Nits: the
image's `HOME` is world-writable (`mkdir -m 1777 /home-strata`), which is a git-config injection
surface should another uid ever gain write in the container (single-uid today); and secret files
are read with `.strip("\n")`, which would drop the trailing newline from an SSH key supplied as a
`/run/secrets` file and could make such a deploy key fail to parse (functionality, not security).

**5. The trusted-proxy assumption — see F4.** Safe as shipped; fragile if the deployment changes.

**6. Remote MCP endpoint, cross-project and blinding — sound.** The endpoint requires an API token
whose account is still a member (re-checked per request), and the token's project must equal the
URL's project (`api.project != project_id` → 403); a non-member gets the same 404 as for a project
that does not exist. The repo root is built from the validated project, and only the read tools are
registered — no write tool and no file-reading tool is exposed. Blinding is enforced: the three
tools that could name an opinion on one record (`why`, `log`, `preview_criterion_change_impact`) are
overridden to filter it, `my_screening_queue` is self-scoped, and the bibliographic `records` tool
cannot carry an opinion because the record schema's `strata` block is `additionalProperties:false`
(dedup metadata only). The project's own `test_hosted_isolation.py` covers all of this over the real
MCP transport and **passed** on this tree (18 tests).

**7. The rest of the scope — no further findings; notable positives.**

- **Authorisation.** Default-deny: any mutating request whose first path segment is not explicitly
  mapped needs `lead`. The adjudication queue needs `ADJUDICATE` even to *read* (so a screener or
  observer cannot see both sides of a conflict). Admin routes under `/p/<id>/-/` carry their own
  lead check. All verified against the running app (`poc/poc5_authz_pathconfusion.py`).
- **The repository cannot run code on the instance (attacker model 4).** `secure_project` points
  `core.hooksPath` at the instance's own hooks directory (`<data>/instance/hooks`, outside every
  project), writes the instance's own hook scripts there, sets `core.symlinks=false`, and refuses to
  serve any project whose working tree contains a symbolic link — the hardening applied before the
  refusal, so even a refused project never runs a repo hook. Confirmed on a real clone: a hook
  planted in the repo's `.strata/hooks` is not run because `hooksPath` points elsewhere
  (`poc/poc6`), and a planted symlink makes that project — and only that project — unavailable while
  the instance keeps serving the rest (`poc/poc7`). The two merge drivers run the trusted `strata`
  binary from PATH, configured in `.git/config` (which a push cannot change), so a push cannot
  substitute them; a crafted `.gitattributes` could apply a driver to an unexpected file, a
  data-integrity concern confined to that one project.
- **Accounts and sessions.** Argon2id; sessions and API tokens stored only as SHA-256; a missing
  account is verified against a dummy hash so timing does not reveal which accounts exist, and a
  non-existent user name accumulates lockout the same way a real one does, so the `locked`/`invalid`
  messages do not enable enumeration. Disabling an account drops its sessions and tokens in the same
  transaction. The audit log is written in the same transaction as the change it records and never
  stores a token or its hash. The per-account lockout is a (standard, accepted) lever for a targeted
  sign-in denial of service, and each unauthenticated attempt costs a 64 MiB Argon2 hash — worth
  keeping in mind for availability, not a confidentiality issue. The `signins` table grows unbounded
  (no pruning); `oidc_flows` is purged opportunistically.
- **Secrets at rest (attacker model 5).** Git-remote credentials are stored as the *name* of a
  secret, and the secret itself is Fernet ciphertext in the `secrets` table; the Fernet key is a
  separate file (`instance/instance.key`, `0600`), so a copy of `instance.db` alone does not yield
  the credentials. (A copy of the whole data directory would include the key — worth stating in
  operator docs.) F3 above is the one place a replayable value is kept in clear.

## Documentation inconsistencies in the previous review

All three noted for this pass are real; each is stale earlier text that the same document corrects
later, so they are internal inconsistencies rather than claims that contradict the code unremarked.

1. **The symlinked-project behaviour.** Choice 7 and "finding 1" (lines 117–118) say a project with
   a symbolic link "stops the instance from starting". Decision 7 (line 79) and the shipped code do
   the opposite: the instance starts and refuses that project alone, naming it
   (`check_project` / `unavailable`, confirmed in `poc/poc7`). The prose should be brought in line
   with the decision.
2. **The flag name.** The summary and choice 4 write `--trusted-proxies` (lines 48, 108); the real
   flag is `--trusted-proxy`, which the document notes once (line 86) but does not fix in the prose.
3. **Decision 2, API tokens.** The decision table (line 74) still reads "existing tokens work until
   revoked"; the afterword (lines 91–95) and the code are the opposite — pre-existing tokens are
   **expired by the upgrade** (`Store.upgrade` / `_expire_tokens_from_before`), and `--days` is
   capped at 365. The table row should be updated.

## One-line summary

The hosted mode is carefully built and mostly holds up under real adversarial exercise; the one
finding that matters for a release is **F1**, a cross-project read-and-import through an unsanitised
staged file name that anyone with push access to one project can set up. The rest are low-severity
hardening items. None of this substitutes for a review by someone who did not write the code.

## What was done about it

Done on 3 December 2026, each with a test written first that failed for the reason the finding gives.
The review above is left as it was written.

| Finding | What changed | Test |
|---|---|---|
| F1 | `UploadStaging.open` holds every name read from `batch.json` to one plain file name and the path it makes to the batch's own directory, and treats a `batch.json` of the wrong shape as an unknown batch. Removing a batch that git tracks (discard, expiry, purge) puts back what git has, so a pushed batch cannot leave the tree dirty and stop the sync loop. The review's third suggestion, purging staged batches on every pull, was not done: it would delete other members' uploads in progress, and the read-side check closes the hole without it. | `test_web_uploads.py` (names, links, shape, tracked batches); `test_hosted_hardening.py::test_a_batch_pushed_to_the_remote_cannot_read_or_import_a_file_outside_the_project`, which pushes a force-added batch from a second clone and reads it as an observer |
| F2 | `__Host-strata_oidc_state`, `Path=/` | `test_hosted_auth_oidc.py::test_the_sign_in_state_cookie_is_host_only_so_a_sibling_site_cannot_plant_it` |
| F3 | `oidc_flows.invitation` holds `accounts.invitation_digest(token)`; the callback uses the invitation by its digest (`use_invitation_digest`). The column keeps its name, and now holds the digest. | `test_hosted_oidc.py` (a dump of the database mid-flow holds no token) |
| F4 | The maintainer chose to make `*` believe the right-most `X-Forwarded-For` entry (`_RightmostForwardedFor`). The compose comment, the wiki page and the option's help now say to name the proxy and when `*` is right. The shipped compose file still uses `*`: a fixed subnet can collide with an operator's other networks. | `test_hosted_proxy_warning.py` |
| F5 | A path with a `.` or `..` segment needs `lead` | `test_hosted_web.py` |
| Nits | The world-writable `HOME` is kept (a `--user uid:gid` needs it to run git). The secret-file newline needed no change; a test shows it. The three stale passages in the earlier review are corrected. | `test_hosted_secrets.py` |

Not done, and the same as the review's own last line: this was still the kind of reviewer that wrote
the code. Task 4.6 stayed open until the maintainer decided on an independent review.

**Status, 4 December 2026:** the maintainer ticked task 4.6 on the strength of these three passes.
That closes the task, not the question above: no review by someone who did not write the code has
been done, and one is still worth having before an instance is exposed to people outside the team.
