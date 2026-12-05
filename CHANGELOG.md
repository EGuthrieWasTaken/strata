# Changelog

All notable changes to `strata` are documented here. Format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- **A worked example** (`examples/bcg-vaccine/`): the 13 BCG vaccine trials of Colditz et al. (1994), built
  through the command line, whose pooled risk ratio, heterogeneity and latitude meta-regression match
  Viechtbauer's (2010) published `metafor` analysis; a test rebuilds it and compares.
- **Standalone binaries** for Linux, macOS and Windows, built and smoke-tested by
  `.github/workflows/binaries.yml` and attached to each release; released container images are signed
  with cosign.
- **Moving a review from Rayyan, Covidence or EPPI-Reviewer** (OpenSpec change
  `add-distribution-and-adoption`, tasks 2.1-2.3). `strata import --format rayyan|covidence|eppi-json`
  imports the records of each tool's export, and `strata screen <stage> --decisions <file> --from <tool>`
  records the screening decisions in it, attributed to `--by` and marked imported, with `--reviewer`
  (Rayyan), `--list` (Covidence) and `--reason TEXT=CRITERION`. A decision that cannot be recorded as made
  here (no matching record, an exclusion reason that names no criterion) is listed, not recorded. Written
  from each tool's documented export format; not yet checked against a real export.
- **An agent can draft manuscript sections** (`generate_report`, kind `analysis`): `strata report` now runs
  on `core/operations`, and the same code backs the MCP write tool.
- **The Zotero integration is checked against a real Zotero** nightly and on pull requests that touch it
  (`.github/workflows/zotero-live.yml`): the Web API with a throwaway account, and the current Zotero
  desktop app under a virtual display.

- **A hosted team instance** (`strata host`; OpenSpec change `add-hosted-team-deployment`). One self-hosted
  instance serves several reviews to several people, each signed in with their own account: local accounts
  (Argon2id passwords, invitations, `strata host user add|invite|disable`) and optional OpenID Connect or
  GitHub sign-in, linked to an account through its invitation. A membership maps a person to one actor and
  role per project (`strata host member add`, or **Members** for a lead in the browser); roles are checked on
  every request, a non-member is told the project does not exist, and the server never shows a reviewer a
  colleague's opinion on a record they have yet to decide. Each project is an ordinary review repository
  synced with its git remote by `strata sync`'s own algorithm: pulled before a page when stale, pushed after
  every commit with exponential backoff, screening committed in per-reviewer batches; a conflicting edit to a
  human-authored file stops pushes and is shown to a lead as mine, theirs or edit. Commits name the reviewer
  as author and the instance as committer. HTTPS only, `Secure`/`HttpOnly`/`SameSite=Strict` expiring
  cookies, rate-limited and logged sign-in, `Host`/`Origin` checks against the public URL; accounts,
  sessions and secrets live in instance state (secrets from the operator or encrypted at rest), never in a
  review repository. The read-only MCP tools are served over MCP's HTTP transport at `/p/<project>/mcp` for
  an API token (`strata host token add`). An example `docker/hosted/compose.yaml` puts Caddy in front for
  TLS. Tested in-process and run on one machine in local-testing mode; **not yet deployed for real, tried
  against a real identity provider, or security-reviewed**. See
  [Running a hosted instance](wiki/Running-a-Hosted-Instance.md).
- **AI participation: the policy, agents as actors, and format 2** (OpenSpec change
  `add-ai-participation`, groups 1; in progress). `strata` still ships no model and makes no network call.
  What is new is the accounting for the ones a review brings. `strata ai enable` turns AI participation on
  for a review (a lead's decision, one commit with their rationale; every kind of work starts `off`) and
  `strata ai policy [KIND [MODE]]` shows or sets what agents may do for each kind of work: `off`, `suggest`
  or `count`. A model the review accepts is registered like a person
  (`strata actor add NAME --kind agent --model MODEL`) and may not hold the role `lead`; its events will live
  in its own files and carry an optional `agent` envelope key naming the model as the agent reported it
  (a claim `strata` cannot verify), the client, and the person who started the server. The key sits
  between `actor` and `seq` and is covered by the digest; an event without it serialises exactly as before.
  `strata verify` rejects an `agent` key anywhere it should not be (format 1, AI not enabled, a person's
  event, a model other than the registered one) and an event under an agent's handle without one. Agents
  are never reviewers by default: a registered agent counts toward a record only when a person assigns it.
  Agreement pairs that involve an agent are labelled `involves_agent` in `derived/irr.json` and in
  `strata irr`, and person-to-person figures are unchanged. See
  [Using AI in a review](wiki/Using-AI-in-a-Review.md).
- **MCP write tools, attributed and policy-governed** (`strata mcp --as HANDLE [--allow-dir DIR]`; OpenSpec
  change `add-ai-participation`, group 3). `strata mcp` always offers reads (now also the assistant's own
  screening queue, the active criteria, the coding forms, the retrieval queue, study suggestions and
  `ai_policy`) and, only when a lead has enabled AI participation and the person agents act for is known,
  a write tool for each family of work the command line can write: screening, adjudication, extraction, risk
  of bias, retrieval, studies, record corrections and notes, deduplication, searches and imports, criteria,
  and running an analysis or drawing the PRISMA diagram. There is deliberately no tool for the policy,
  actors, assignment, configuration, `init`, `clone`, `doctor`, `sync` or the merge commands, and a test
  holds every mutating command to either a tool or a reserved list. Each write names the model as the agent
  reports it and gives a rationale, and the policy for its kind of work is checked on every call: `off` is
  refused and records nothing, `suggest` records a suggestion that changes nothing, `count` carries the work
  out under the agent's own handle with the `agent` key on every event. A commit made for an agent is
  **authored by the agent and committed by the person** (`claude-opus (via ada)` at an `agents.invalid`
  address) with `Strata-Agent`, `Strata-Invoked-By`, `Strata-Via` and `Strata-Model` trailers, which
  `strata log --actor` finds. File arguments are resolved and confined to the review and `--allow-dir`;
  `run_analysis` cannot force past a guardrail or acknowledge a warning. A result never says whether anyone
  else has decided a record or agrees. The server's instructions state the policy in force; the old "writes
  are for humans only" wording, the `mcp-server` design's "Why read-only", overview non-goal N5 and the
  `openspec/config.yaml` proposal rule are rewritten to match. The PRISMA diagram is now drawn by a shared
  operation (`strata.core.operations.render_prisma`) that the command and the tool both call.
- **The AI ledger, disclosure that cannot go stale, revoking and auditing** (`strata ai report | revoke`,
  `strata audit --ai`, an AI line in `strata status`; OpenSpec change `add-ai-participation`, group 4).
  `strata ai report` gives, for each agent and kind of work, the suggestions made and what became of them,
  the decisions that took effect as the agent's own (and how many filled a reviewer's place), how many a
  person later changed, who ran it, through which client and when, from the event log and the commits. The
  generated Methods text and PRISMA 2020 checklist items 8, 9 and 11 are written from the same ledger:
  they name each model (as self-reported, not verified), the kinds of work and the mode, how many suggestions
  were adopted and rejected, how many decisions counted, and count people and models apart ("two people and
  one AI model"); they no longer assert that no automation tools were used when one was, and a review that used
  no AI gets exactly the wording it had. `strata ai revoke AGENT --by LEAD` deactivates an agent and puts every
  screening decision of its that still counted in the stale queue with the reason `agent-revoked`; its history
  stays. `strata audit --ai --sample N --seed S` re-presents a reproducible sample of agent decisions no
  person has independently decided.
- **Suggestions** (`strata suggestions list | show | adopt | reject`, `/suggestions`; OpenSpec change
  `add-ai-participation`, group 2). In `suggest` mode an assistant proposes and a person decides. A
  suggestion is validated by the real operation's own checks without its write (a `dry_run` on the screening,
  criteria, retrieval, studies and adjudication functions), recorded as a `suggestion` event in
  `events/suggestion/<agent>.ndjson` and taking part in no fold, count or view, so it cannot move a result.
  A criteria suggestion carries the number of decisions it would make stale. Adopting runs the operation as
  the person, after checking it again against the review as it now is, with their own rationale: the events
  are theirs, carry no `agent` key, and one `suggestion-resolve` event in the same commit links the
  suggestion to them; if the criteria changed since, they must confirm. Rejecting keeps the reason. A later
  suggestion from the same agent for the same thing supersedes an earlier unresolved one. While reviewers
  are blinded a suggestion about a record is hidden from a reviewer assigned to it until they have decided
  (`[ai] show_suggestions = "always"` shows it at once, and opinions that could have been steered by one are
  left out of independent agreement, `excluded_informed`). `strata why` now lists the screening and
  adjudication decisions on a record, once the record is decided, with the AI label on an agent's, and the
  suggestions made about it; the web interface labels agent work with an icon and the words "AI", the
  reported model and the person who started it, never by colour alone.
- **`strata migrate` and format 2.** Required by the repository format since it was written and never
  needed until now. A review stays in format 1 and behaves exactly as before until its lead asks for a
  feature that needs format 2 (`strata ai enable` runs the migration in the same commit) or runs
  `strata migrate`: forward-only, idempotent, one commit with a rationale, no history rewritten. `strata
  status` says when a newer format is available and changes nothing; a build that predates format 2
  refuses such a repository (`E_SCHEMA_TOO_NEW`) instead of folding an agent's opinion as a person's.

- **Zotero integration** (`strata zotero link | pull | push | status | open`; OpenSpec change
  `add-zotero-integration`). Optional, and nothing in a review needs it: Zotero holds the documents,
  `strata` holds the decisions, and no screening decision ever crosses. `link` uses Zotero's local API when
  the desktop app offers it (no key, nothing leaves the machine) and the Web API otherwise, and maps the
  records to Zotero items by DOI, then PMID, then title, year and first author, in the committed
  `integrations/zotero.ndjson`; an item that matches nothing is listed, a close one is offered as a
  candidate, and neither is guessed at. `pull` brings a collection in as an import source (`--search` for a
  database search's results, `--via` for a hand-built collection, which PRISMA counts as another method) and
  keeps the collection's name in the import manifest; where Zotero's bibliographic metadata has improved
  for a linked record the correction is an ordinary `record-amend` event. `push` puts the included studies
  in a collection: it creates what Zotero lacks, otherwise only adds items to the collection, refuses an
  item edited in Zotero since `strata` last saw it, and never deletes or overwrites. `strata retrieve` shows
  which reports have a file in Zotero, opens it, and records the Zotero item key in the full-text manifest
  instead of a path; `strata screen` at a full-text stage says where the full text is, and a deleted item or a
  Zotero that is not running changes only that line. A Web API key lives in the operating system keychain
  (optional `strata-review[zotero]`) or in `STRATA_ZOTERO_API_KEY`, never in the repository. Written
  against Zotero's documentation and tested against a stand-in for Zotero 6 and 7; **not yet run against a
  real Zotero**. See [Using Zotero](wiki/Using-Zotero.md).
- **Searches and imports in the web interface** (OpenSpec change `add-web-ui-write-surfaces`). `/searches`
  lists the recorded searches with their dates, hits, whether their query is missing and what has been
  imported from each; `/searches/new` records one (the date defaults to today; blank query is recorded as
  missing and flagged; "re-run" makes a superseding search); a search takes its export files by file chooser
  or drag and drop and `/import` takes records found by other methods. Every upload goes through a review
  that runs the import pipeline's own dry run per file (new, matched, rejected rows with reasons, already
  imported, a sheet chooser for workbooks, a column mapping for CSVs) and imports only on confirmation, each
  file as its own commit through the same `strata.core.operations` the command line uses; a test holds the
  results byte-identical to `strata search add` and `strata import`. The dashboard now names searches
  missing their query and searches with no export imported yet, each linking to the search. A real-browser
  smoke test (`tests/browser`, optional) drives the whole flow.
- **Correcting a record, adding a criterion and assigning reviewers in the web interface** (OpenSpec change
  `add-web-ui-write-surfaces`). `/records/<id>` has a form that corrects a field with a rationale, `/criteria/new`
  adds a criterion (stating that it is recorded as tightened, and always asking for a rationale), and
  `/assign/<stage>` assigns reviewers, with a count of what a filter matches before anything is saved and the
  parser's message when it does not parse. `strata fix`, `strata criteria add` and `strata assign` now call the
  same operations in `strata.core.operations` (as `search add` and `import` already did), so a screen and its
  command record the same commit; tests hold the two to the same files, message and trailers, and the same
  stale decisions after a criterion is added. The command line is unchanged except as listed under Changed
  and Fixed.
- **Full-text retrieval and study grouping in the web interface** (OpenSpec change
  `add-web-ui-write-surfaces`). `/retrieve` lists the reports sought and `/retrieve/<report>` records an outcome
  (retrieved with a source and version, interlibrary loan requested, not retrievable with a reason, or put back
  in the queue) with a rationale; it has no file or path field. `/studies` shows the included reports as
  studies with the suggestions and their evidence and forms to group or split reports, each requiring a
  rationale; viewing it records nothing. `strata retrieve --report --outcome` and `strata studies --group` /
  `--split` call the same operations, held to identical commits by tests. Keeping a suggestion separate is
  still command line only.
- **Upload handling for the web interface** (`strata.web.uploads`; capability `web-uploads`, OpenSpec change
  `add-web-ui-write-surfaces`). `strata serve` refuses a form post larger than its declared limit before reading
  it (100 MB for a file upload, `--max-upload-mb N` to change; 1 MB for any other form), refuses one that
  declares no size, more than 20 files, and a text field over 1 MB, and does all of that only after the session,
  `Host` and `Origin` checks. Browser file names are never paths (`sanitise_filename`). Uploads wait in
  `.strata/tmp/uploads/<id>/` under an unguessable id until confirmed, and are deleted on confirm, discard,
  start-up and after an hour. Only bibliographic exports are accepted, by the detection `strata import` uses; a
  PDF is refused with the reason. A new review's `.gitignore` now ignores `/.strata/tmp/` and `/.strata/lock`;
  for existing reviews the staging area is excluded locally (`.git/info/exclude`), which needs no commit. The
  search and import screens above use it.
- **The repository lock is the operating system's** (`strata.core.lockfile`; OpenSpec change
  `add-web-ui-write-surfaces`). It was a file whose existence meant "held", so a `strata` killed mid-write left
  it behind and every later write failed after 30 seconds until someone deleted `.strata/lock`; and nothing
  actually took it. It is now a `flock` (a byte-range lock on Windows), so a holder that dies, however it dies,
  holds nothing. A command that finds a lock its holder died holding takes it over and says so. `strata search
  add` and `strata import` now take it for the length of their write and commit, so a terminal and `strata
  serve` cannot interleave; a command that cannot get it in 30 seconds names the process that has it. Its
  tests run on Windows and macOS as well as Linux in CI, and pass.

- **The wiki** (`wiki/`, 41 pages; the `project-documentation` spec). A home page with Installation,
  Quickstart (a whole single-reviewer review run on invented example data), Git for reviewers and a practical
  guide for every stage (setting up, searching and importing, duplicates, screening, adjudication and
  agreement, changing criteria mid-review, full texts, study grouping, extraction, risk of bias, analysis,
  reporting, working with others, the web interface), concept pages (staleness, criteria versions and
  direction, deduplication, blinding, the review folder, a glossary), configuration, the filter language,
  recovery and troubleshooting, known limitations, and the methods and statistics references. The command
  reference is generated from the program's help text (`scripts/build_wiki_reference.py`); `scripts/check_wiki.py`
  checks links, headings, the sidebar and that every `strata ...` example names a real command and option (it
  runs in the docs workflow and in the tests). `.github/workflows/wiki.yml` copies `wiki/` to the GitHub wiki
  when it changes on `main`.
- Fixed while writing it: `strata verify` reported every character of an absorbed record's id as an unknown
  record after any automatic merge (so `strata sync` and `strata clone` of a review with a merge failed); the
  help example for `strata studies` put `--why` after the command; and the web interface's header said
  "signed in as" with nothing after it on the criteria pages and "signed in as None" on the history page.

- **M6: more import formats** (task 2.4 of OpenSpec change `add-distribution-and-adoption`). `strata
  import` reads EndNote XML (`.xml`; unescaped `&` and HTML entities repaired, one bad record set aside
  rather than losing the file, DOCTYPE and entity declarations refused), Excel workbooks (`.xlsx`, first
  sheet or `--sheet NAME|N`, read with the standard library only, never evaluating a formula, with caps on
  file size, unpacked size, rows, columns and cell length) and plain-text citation lists (`.txt`;
  Vancouver and APA layouts, best effort: records are flagged `best-effort-parse` and deduplication leaves
  them for a person). Golden fixtures, unit, integration and fuzz tests; the fuzzing found four ways a
  corrupt workbook could escape as the wrong exception, all fixed. Not built: the Covidence, Rayyan and
  EPPI-Reviewer migration imports.
- **M5.1: container image** (OpenSpec change `add-container-image`, in flight until its release-tag
  publish and signing are done). A multi-stage `Dockerfile` (locked dependencies, `git`, non-root uid
  10001, `safe.directory = *` in the system git config, a `/healthz` health check, the base image pinned
  by digest), `.dockerignore`, an entrypoint that makes `serve` container-ready (all interfaces, a
  generated token, a localhost public URL, no browser), `compose.yaml`, CI `container` jobs on amd64 and
  arm64 with hadolint, a smoke test (`scripts/container_smoke.sh`) and a native-versus-image determinism
  comparison, `.github/workflows/container.yml` (builds both architectures, publishes to GHCR as
  `sha-<commit>`, `pr-<n>` or `edge`, and smoke-tests what was published), GHCR publishing with an SBOM
  and provenance on release tags, and a nightly from-scratch build. `strata serve` gained `--public-url`
  / `STRATA_PUBLIC_URL` (Host and Origin are validated against it; DNS-rebinding protection stays),
  `STRATA_TOKEN`, and an unauthenticated `GET /healthz`; `strata --version` now exists. CI builds and
  smoke-tests the image on both architectures. Not yet done: the release-tag publish (no release is
  tagged), cosign signing, and trying it by hand on Docker Desktop, with an SSH agent and with
  `compose.yaml`. See `docs/container.md` and [Running in a container](wiki/Running-in-a-Container.md).
- **M6: CI for review repositories** (OpenSpec change `add-review-repository-ci`, in flight). `strata
  init --ci [--ci-ref REF] [--methodologist LOGIN]` installs a workflow that, on pull requests, runs `strata
  verify`, comments what the change does to the review (records entering and leaving, decisions invalidated,
  conflicts opened) and labels a change to the criteria `protocol-amendment` with a review request to the
  methodologist. It calls the reusable workflow `.github/workflows/review-ci.yml`; `actions/verify` is a
  composite action that installs `strata` from its own checkout and runs `strata verify`. New helper
  commands `strata ci amendment` and `strata ci comment`; `strata status --json` gained `included` and
  `stale_included` per stage. Written and tested locally (the workflow's shell steps run against a fake
  `gh`); not yet run on GitHub and no release tag exists yet. See `docs/m6-plan.md`.
- **M5.1: `strata sync`** (capability `collaboration-sync`). One command to share a review through
  a git remote: it refuses a dirty tree, fetches with the 2/4/8/16-second retry, fast-forwards or
  merges, puts merged event files back in canonical order and re-links their hash chains (writing
  a `relink` event), regenerates the derived views, verifies, and restores the repository
  untouched with nothing pushed if verification fails; then it pushes (up to three rounds when
  someone pushed meanwhile) and says what changed in terms of people and decisions. Dual
  screening never conflicts; a criterion reworded by two people is shown as `mine` and `theirs`
  and settled with `--resolve mine|theirs`, a prompt or an editor. `strata merge-regenerate` and
  `strata merge-records` are the git merge drivers `init` and `doctor --fix` install; the records
  driver merges field by field and its decisions become `record-amend` events. A clone without
  the drivers still syncs. E2E-02 now runs two CLI-driven collaborators through repeated syncs.
  Partial: the rebase strategy and the editor option are lightly tested; see `docs/m5-1-plan.md`.
- **M5: reporting** (OpenSpec change `add-prisma-reporting`, in flight until its open
  item closes). `derived/counts.json` holds every PRISMA 2020 count, derived from the
  import manifests, records, decisions, retrievals and study grouping and partitioned by
  where each record was found, with the reconciliation identities asserted
  (`E_COUNT_RECONCILE` in `strata verify` and before any report). `strata prisma` draws
  the flow diagram (SVG, PDF, PNG, JSON with the `PRISMA2020` R package input; one or two
  columns; reasons beyond six collapsed with the full table beside it; a DRAFT watermark
  and `--allow-stale` while decisions are stale) and `/prisma` shows it live. `strata
  report checklist [--status]` writes the 27-item checklist as auto-filled, auto-located
  or author, with item 24c generated from the criteria-change events (what each
  amendment invalidated and what became of it) and funding and competing-interest
  statements read from new `[project.funding]` and `[project.competing_interests]`
  tables. `strata report methods|results|characteristics|amendments|rob|manuscript`
  drafts those sections (and a risk-of-bias table and traffic-light plot) under the
  rules for generated prose, with pandoc export to docx, LaTeX and HTML; a Discussion or
  Conclusion is refused. `strata export bibliography --set included|excluded-at-fulltext|
  all-screened|not-retrieved` (BibTeX, CSL-JSON, RIS) and `strata export package` (no
  full text, a required data licence, deterministic bytes). New tests: P11 over random
  review histories, E2E-03 through to the package, E2E-01's generated amendment and
  reconciled counts, golden flow diagrams. The checklist wording is Table 1 of the
  PRISMA 2020 statement word for word, pinned by a fixture parsed from the article. Open:
  the generated Methods have not had a methodologist's review. See `docs/m5-plan.md`.
- **M4: analysis** (OpenSpec change `add-meta-analysis`, in flight until its last
  test-suite item closes). `strata analyze [<id>] [--all] [--check]` runs the
  versioned `analysis/<id>.yaml` specifications and writes
  `analysis/results/<id>/` (`estimates.json`, `studies.tsv`, `summary.md`, plots,
  and `run.json` with an `input_digest` that distinguishes stale data from a
  changed tool). The native `stats` package computes effect sizes with
  conversions from t, F, r, chi-square and p; common-effect and random-effects
  models with eight `tau^2` estimators, Knapp–Hartung with `metafor`'s ad hoc
  truncation, Q / I² / H² with a Q-profile interval, prediction intervals and
  meta-regression; aggregation, a multilevel working model and CR2 cluster-robust
  inference for dependent effects; Egger, Peters, Harbord, Begg, trim-and-fill
  and PET-PEESE; and leave-one-out, influence diagnostics and cumulative
  analyses. All of it is compared with committed `metafor` / `clubSandwich`
  fixtures (`tests/statistical`, 1e-8 relative), the Borenstein, BCG, Raudenbush
  and Niel-Weise examples, property tests (P12 among them) and every numerical
  edge case. Plots (forest, funnel, Baujat, bubble) are deterministic SVG and
  PDF drawn without a plotting library and compared byte for byte with committed
  files. Fourteen named guardrails are recorded in `run.json`; the underpowered
  bias-test guardrail blocks (exit code 8) unless `--force` is given. New:
  `strata diff <ref>..<ref>` (criteria, records, pools, included studies and each
  committed pooled estimate), analyses in `strata status` and `strata verify`,
  the `/analysis` and `/analysis/<id>` web screens, a `single-group-proportion`
  extraction design, and a nightly `metafor-live` job that installs R and fails
  when a regenerated number drifts. Open: the Hedges & Olkin worked example.
  The macOS and Windows byte-identity runs and the nightly `metafor-live` job have
  both run on GitHub and pass. See `docs/m4-plan.md`.
- **M3: full text and extraction** (archived OpenSpec change
  `add-full-text-and-extraction`; four new capability specs —
  `full-text-retrieval`, `study-grouping`, `data-extraction`, `risk-of-bias`).
  `strata retrieve` works the retrieval queue and writes `retrieval` events and
  the committed `fulltext/manifest.ndjson` (documents identified by identifier
  and version, never by file hash; a fixed vocabulary of not-retrieved reasons;
  opt-in Unpaywall links, never a download). `strata studies` groups reports into
  studies and splits multi-study reports, with suggestions from shared
  registrations, authors and samples, follow-up wording and mutual citation.
  `strata extract` (`init`, forms with `value @ source` locators, `--missing`,
  scripted `--set` / `--effect`, `--reconcile`) with unit conversion (time, mass,
  length, dose, project extensions, `E_UNIT`), effect entry for every reported
  form (means with SD/SE/CI, 2x2 tables, correlations, test statistics,
  p-value only, pre-post, pre-computed) following `metafor`'s conventions with
  the size shown as you type, six data-quality guards with auditable
  acknowledgements, and dual extraction with field-by-field reconciliation.
  `strata rob` with RoB 2 algorithmic suggestions and recorded overrides,
  ROBINS-I, Newcastle-Ottawa, and custom instruments; judgements are available as
  `rob_overall` / `rob.<domain>` in filters and exports. `strata export effects`
  (csv, tsv, json, xlsx, rds) and `strata export provenance`. `strata verify`
  enforces `E_ORPHAN_EXTRACTION`, `E_MISSING_EXTRACTION`, `E_UNIT` and
  `E_EFFECT_INPUTS`; `strata status` lists studies with missing values. Web
  screens `/extract`, `/extract/<study>`, `/extract/<study>/reconcile`, `/rob/<study>`.
  New tests include E2E-03 (to the analysis step), the extraction half of E2E-06,
  and loading the export into real `metafor`. See `docs/m3-plan.md` and
  `docs/rob-instruments.md` for what is partial (RoB 2 has not been compared with
  Cochrane's own tables; no official question wording is bundled).
- A study excluded at an earlier screening stage is no longer an included study,
  so a title/abstract reversal leaves its extraction as an orphan rather than live.
- Domain commands no longer fail on an empty commit when nothing changed.

- The specification now lives entirely in [OpenSpec](openspec/README.md):
  29 capability specs under `openspec/specs/` (M0–M2.1), each with a
  `spec.md` of requirements and WHEN/THEN scenarios and a `design.md` of
  rationale and worked examples, and the unbuilt milestones as change
  proposals under `openspec/changes/`. The long-form `docs/spec/` documents
  were converted and then retired (archived OpenSpec change
  `retire-docs-spec`): the overview, roadmap, and open questions moved to
  `docs/`, and every reference in code, tests, scripts, workflows, templates,
  and JSON Schemas now cites `openspec:<capability>#<requirement>`.
  `scripts/check_docs.py` was rewritten (links, anchors, config blocks, a
  capability index, resolution of every `openspec:` reference, and a guard
  against references to the retired directory) with unit tests, and the
  `docs` CI job also runs `openspec validate --all --strict` (OpenSpec 1.13.2,
  telemetry disabled). The OpenSpec Claude Code skills and `/opsx:*`
  commands are installed under `.claude/`.
- Planned (OpenSpec change, not yet implemented): a self-hosted team instance
  with per-user accounts and an automatic git sync loop
  (`add-hosted-team-deployment`), following the decision to support hosted
  collaboration with git as the backend (`docs/open-questions.md`, Q11). It
  builds on the container image described above.

- A fuzz corpus for `ingest.parsers` (`tests/fuzz/`, `hypothesis`-driven
  mutation of the real fixture corpus, wired into the nightly `fuzz` job)
  and a requirement-traceability report (`scripts/traceability_report.py`,
  an advisory CI job uploading it as a build artefact) per
  `docs/spec/14-testing.md` §6/§10.5. New property tests close the M0 gap
  for **P3** (serialisation round-trip) and **P7** (alias acyclicity);
  P1/P2/P4/P5/P6/P9/P13 and four `strata verify` error-code tests were
  retrofitted with the `@pytest.mark.req(...)` marker the report reads.
  New `tests/e2e/test_e2e_07_...` and `tests/benchmark/test_import_performance.py`
  close two previously-untested M1 acceptance-checklist items.
- `strata records list [--filter EXPR] [--format tsv|json|csl] [--all]`,
  `strata records show <id>`, `strata why <id>`, and
  `strata fix <id> --field <f> --value <v> --by <actor>`
  (`docs/spec/10-cli.md` §2), plus the filter expression language §3
  requires (`strata.core.filters`: a hand-written recursive-descent parser
  and AST interpreter, no `eval`/`exec`, with a static nested-quantifier
  guard against catastrophic regex backtracking in `matches`). `strata why`
  walks the event log for a record's full search → import → dedup
  provenance chain, satisfying that part of the M1 acceptance bar. Record
  ids may be abbreviated to any unambiguous prefix, as in git, for these
  three commands. All new modules at 100% line+branch coverage.
- `strata dedup [--by ACTOR] [--review] [--strict] [--undo CANONICAL ABSORBED]`:
  thresholds and actions (`docs/spec/05-workflow-import.md` §3.4), field-wise
  merge semantics with `strata.field_provenance` and an `aliases.ndjson`
  entry per merge (§3.5, nothing ever deleted), an interactive `--review`
  queue (`[m]erge`/`[k]eep both`/`[s]kip`/`[o]pen both`/`[?]help`, §3.6),
  sticky judged-pair tracking so a merged, kept, or undone pair is never
  re-raised, and `--undo` to reverse a wrong merge. `strata.dedup.merge` and
  `strata.dedup.engine` are the new pure-merge and repo-orchestration
  modules; both at 100% line+branch coverage.
- A labelled dedup benchmark (`tests/fixtures/dedup-benchmark/`, 55
  synthesised records — not a real ASySD/`revtools` export, see that
  directory's `README.md`) enforced by
  `tests/integration/test_dedup_benchmark.py` and published at
  [`docs/dedup-benchmark-results.md`](docs/dedup-benchmark-results.md)
  (§3.8: recall 1.000, false-merge rate 0.0000 against the v1 targets of
  >= 0.95 / <= 0.001). `strata.dedup.benchmark` holds the metric
  definitions; `scripts/dedup_benchmark.py` regenerates the report from the
  same function the test asserts against, so they cannot drift apart.
- A 50,000-record dedup performance check (`tests/benchmark/`, advisory CI
  tier per §3.7's normative time/memory budget — not part of the blocking
  merge gate, per this file's own sub-objective 6 notes below).
- The deduplication engine's pure blocking and scoring functions
  (`strata.dedup.blocking`, `strata.dedup.scoring`): all six
  `docs/spec/05-workflow-import.md` §3.2 block keys (including a genuine
  128-permutation MinHash/LSH over title 3-grams), and the §3.3 pairwise
  scoring formula with its DOI veto. Property-tested for symmetry (P8).
- `strata import`: copies a bibliographic export unmodified, parses it,
  normalises and assigns record ids, appends to an existing record's sources
  on an exact-id match instead of duplicating it, and commits — idempotent by
  file digest, one commit per file. Adds `records/records.ndjson` read/write
  (`core.records`), the `record` and `import-manifest` JSON schemas, and a
  `strata verify` check for every record's schema.
- Bibliographic export parsers for CSL-JSON, RIS, BibTeX, PubMed/MEDLINE, and
  CSV/TSV (`strata.ingest.parsers`), tolerant of the malformations
  `docs/spec/05-workflow-import.md` §2.1 requires (BOM, CRLF/CR, non-UTF-8
  encodings, missing RIS `ER` lines, HTML entities), with a golden fixture
  corpus under `tests/fixtures/exports/`. CSV/TSV column mapping
  (`strata import --map field=Column,...`) and detection profiles for six
  platforms (Scopus, Web of Science, EBSCOhost, ProQuest, Dimensions, Google
  Scholar via Publish or Perish) under `strata.ingest.profiles`.
- The pull-request gate: tiered CI (`lint`, `test-fast`, `test` across a 3 OS
  x 3 Python matrix, `statistical`, `determinism`, `coverage`, `docs`,
  advisory `benchmark`/`codeql`), the always-running `gate` check, and the
  specification integrity checks in `scripts/check_docs.py`.
- M0 substrate: canonical serialisation (`core.canon`), identity and
  normalisation (`core.ids`), the event log and hash chain (`core.events`),
  the pure fold (`core.fold`), repository discovery and locking (`core.repo`).
- `strata init`, `clone`, `doctor`, `config`, `actor add|list|deactivate`,
  `verify`, `status`, `log`.
- `.gitattributes`, merge driver installation, and versioned git hooks
  (`pre-commit`, `commit-msg`, `post-merge`, `post-checkout`).
- **The browser tests run in CI.** A `browser` job (on every pull request that touches code, part of the `gate`) and
  a nightly one on Linux, macOS and Windows install the Playwright pinned in `tests/browser/package.json` and its
  lockfile, with Chromium, and run `tests/browser`: every screen of seeded reviews (`scripts/seed_review.py`) for
  reflow at 320 and 640 px, contrast in light and dark, reduced motion, the flow with JavaScript off, markup in a
  record, and the criteria preview keeping the session token out of the address. `STRATA_REQUIRE_BROWSER=1` makes a
  missing stack fail the tests instead of skipping them, so a broken install cannot look like a pass. Dependabot
  keeps Playwright current.
- **The hosted instance in a real browser** (#91). `scripts/seed_hosted.py` builds a scratch instance (two
  projects on bare remotes, a lead, a screener and an observer), and `tests/browser/test_hosted_browser.py`
  drives it in Chromium with each person in a browser context of their own: layout, contrast and motion on its
  own pages, no token-carrying form sent with GET, blinding, roles, the last-sync indicator, a conflict with the
  remote resolved by the lead, the sign-in rate limit and the end of a session. A new `keys` scenario drives the
  screening shortcuts and Finish session. `docs/chrome-pass.md` gains Part H for the same by hand.

### Changed

- **A digit key on the screening screen ticks a reason and no longer excludes** (#86). `1` to `9` tick or
  untick; `e` records the exclusion, and with nothing ticked says so in place. Reasons are numbered as
  `strata screen` numbers them and an inclusion criterion reads "Not met: ...". Skipped records are offered
  again when the rest are done, the counter counts decisions, and a refused decision comes back on the same
  screen with the place, the ticks and the note kept.
- **Changing your own screening decision in the browser needs a reason** (#83). It is kept in the event's
  note and listed in the batch's commit message. On the re-screening screen the last reason given is offered
  again.
- **Screening commits have one generated subject**, from the browser and the command line alike:
  `screen(title-abstract): screen 200 records (183 exclude, 17 include)`.
- **The dashboard counts distinct records**, as `/records` does, and says how many were imported and how many
  merged as duplicates; its "Stale records" column and the re-screening screen's "N of your decisions" each say
  what they count (#87, #88).
- **`/history` has When and Why columns and a record's provenance is written as sentences** with dates and
  reasons, in place of event names, stored keys and Python values (#87). Times are shown in UTC.
- **`/assign/<stage>` shows who has what** (assigned, decided, waiting) and lists the assignments made;
  analysis pages say what "current" means and warn when screening decisions are stale (#88).
- **Refusals in the browser are in the reviewer's words**, with the setting or code in a muted line beneath
  (#90). The command line's messages are unchanged.
- **`/records`, `/history` and the other short tables stack into cards on a narrow screen**; the wide tables'
  scroll boxes have names of their own and are tab stops only while they scroll (#89).
- **`strata serve`'s session cookie is named after its port** (`strata_session_<port>`), so a browser with a
  cookie from an earlier version opens the printed address once more (#85).
- **`derived/counts.json` gains `studies_from_split_reports`** and two reworded identities (#84); it is
  regenerated by the next command that commits. Until then `strata verify` reports the file out of date, and
  `strata verify --fix` brings it up to date.

- **Only the opinions of the actors assigned to a record resolve it.** The specification has always said
  `opinions = latest event per assigned actor`, but the fold reduced every actor's events and compared
  their number with the number assigned, so an actor who was never assigned (decisions imported for them,
  an adjudicator who screened) could stand in for an assigned reviewer. For people that was an edge case;
  for AI agents it would have made an unassigned model a free second reviewer. The fold now follows the
  specification: an unassigned actor's opinion stays in the log, in provenance and in
  `ScreeningState.unassigned`, and counts for nothing. **A review that contains such an opinion may resolve
  differently than it did.** `strata verify` warns (`W_UNASSIGNED_OPINION`) and names the records where the
  result would have been different; `strata assign` makes an opinion count. The default assignment (every
  active `screener` and `lead`) never includes an agent.

- **A pull request that changes only documentation skips the test jobs** (OpenSpec change
  `skip-tests-for-docs-only-prs`, capability `ci-gate`). The `README.md`, `CHANGELOG.md` and `CONTRIBUTING.md` at
  the root and everything under `docs/`, `wiki/` and `openspec/` count as documentation; a new `code-changes`
  job (`scripts/ci_changes.py`) reads the changed files and `test-fast`, with every job that waits for it
  (`test`, `statistical`, `determinism`, `coverage`, `benchmark`, `traceability`), runs only if something else
  changed. `lint`, `docs` and `gate` always run, a push to `main` runs everything, and anything the script cannot
  tell (a missing base commit, a `git` that fails, no changed files) runs everything too. A rename counts as a
  deletion and an addition, so moving a source file into `docs/` is still a change to code. `gate` waits for
  `code-changes`, so a classifier that did not run fails the gate instead of skipping the tests. Before this, a
  README edit waited about two hours for the full matrix. Tested against real `git`, with each guarantee checked
  to fail when broken, and seen working on GitHub: the pull request that archived the change (#75, only files
  under `openspec/`) skipped every test job and was mergeable about a minute after it was opened.
- **`strata fix` corrects authors and years, keeps a record's identity in step, and skips no-ops.** It could
  only edit plain-text fields; it now also takes `--field author` (`Family, Given; Family, Given`, a name with
  no comma kept whole), `--field year` (four digits; the month and day are kept) and `--field issued` (`YYYY`,
  `YYYY-MM` or `YYYY-MM-DD`), and the web form offers the same. A DOI, PMID, PMCID or ISBN is stored as an
  import stores it (`https://doi.org/10.1000/ABC.` becomes `10.1000/abc`), an empty value removes the field
  (a title cannot be removed), and a value the record already has records nothing, commits nothing and needs
  no reason. A field that is not metadata is refused with the list of those that are. The record keeps its
  id, as the specification has always said, and when a correction changes how it is identified (a DOI, or the
  year of a record with none) the id the corrected identity gives becomes an alias of it: an export carrying
  the corrected value, or still carrying the old one, is now matched to the record instead of being added as
  a second record, and a correction that gives a record another record's identity names that record so
  `strata dedup` can merge them. `strata why` and the record page show authors and dates as text.
- **`strata assign` refuses a handle that is not an active actor of the review.** It used to record an
  assignment to any handle, including a typo, which left records in a queue nobody could work. It now refuses
  (exit 2, nothing written, with or without `--no-commit`) a handle that was never added or has been
  deactivated, names each one, and lists the actors who can be assigned:
  `error: cannot assign 'ghost' (not an actor of this review); eligible actors are ['ethan', 'sam']`. The web
  form was already limited to these actors and now gives the same message.
- Commands that change what the derived files show now regenerate all of them, not just the counts: a commit by
  `strata import`, `dedup`, `fix`, `assign`, `retrieve` or `studies` can include changes to `derived/pool.tsv`,
  `conflicts.tsv`, `stale.tsv` and `irr.json` as well as `counts.json`.

### Fixed

- **Two writers on Windows no longer fail with `PermissionError` on the repository lock.** The lock file
  is removed on every release, and on Windows an open that lands while that removal is under way is
  refused (a sharing violation, which the C runtime reports as EACCES). The writer that was refused died
  on the error instead of waiting for the lock it was about to be given; it now tries again until its
  timeout and, if the file will not open by then, raises the error as it is. On other systems a refusal is
  still raised at once. Seen once in CI, in `test_two_writers_on_one_file_number_and_chain_their_events_in_turn`
  on Windows with Python 3.11.
- **Hosted instance security, third pass** (`docs/security-review-hosted-3.md`): a `batch.json` pushed to a
  project's remote could make the import-review page read, and a lead's confirmation import, a file outside
  the project (another project's records among them), because a staged file's name was trusted when read
  back; a staged name is now checked as it was when written, and a pushed batch no longer stops that
  project's sync. Also: the sign-in state cookie is `__Host-` prefixed (login CSRF through a sibling
  site), an invitation carried through a sign-in provider is held as a hash, `--trusted-proxy '*'`
  believes the right-most `X-Forwarded-For` entry rather than the one a client writes, and a request
  path with `.` or `..` in it needs the lead role, whatever its first segment says. The state cookie's
  new name signs out nobody, but a sign-in begun before the upgrade must be started again.
- **Hosted instance security** (`docs/security-review-hosted.md`): a symbolic link pushed to a project's
  remote is now checked out as a plain file (it could otherwise lead the screens outside the project), an
  invitation can no longer be used twice by concurrent requests, a new password signs out the old
  sessions, the only lead of a project cannot be demoted, and a remote URL with a password in it is
  refused whatever its scheme.
- **Commits could interleave.** `strata analyze`, `prisma`, `report`, the interactive commands, several web
  routes and the screening-batch commit staged and committed without the repository lock, so two at once
  could fail with git's "Another git process seems to be running" or sweep up each other's files. Every
  commit now holds the lock (re-entrant within a thread), and `analyze`, `prisma` and `report` hold it
  from their first write to their commit.
- **Two writers on one event file could number two events alike** (the web UI and the command line for
  one reviewer, say), because the next sequence number and chain link are read from the file before the
  append. Each append now holds the repository lock.
- **`strata criteria edit` and `retire` took no repository lock**, so either could interleave with
  another process's operation; they now run through `core/operations` under the lock, as `criteria add`
  does.
- **The Zotero link, after its first run against a real Zotero** (10.0.8; `docs/zotero-real-run.md`).
  `strata zotero link` and `pull` failed through the desktop app's local API, which sends each item's
  CSL-JSON as a string; it is now read, and the probe checks the shape it reads. One item with a date such as
  `11/1984` no longer stops a whole pull. A PMID is pushed into Zotero's own PMID field where the item type
  has one and is read back from `extra`, so a record with only a PMID matches. `strata zotero open` hands the
  link to the operating system instead of the browser, which did nothing until a prompt was approved. The
  desktop app's item versions, which are not the Web API's, are no longer recorded as if they were. The test
  stand-in follows the captured responses, which `tests/unit/test_zotero_real_captures.py` replays.
- **Screening in the browser was never committed** (#83). `strata serve` now commits each reviewer's batch
  when the session ends (the new **Finish session** button, any other page, stopping the server), at the 200th
  uncommitted decision, after 15 minutes without one, and at startup for what an earlier server left. One web
  decision used to leave a dirty tree, four `E_DERIVED_DRIFT` errors and a `strata sync` that refused.
- **Splitting a report into two studies made `/prisma` refuse to draw** with `E_COUNT_RECONCILE` (#84).
  Reports of included studies are counted once each and the bound on studies allows for splits. A failed
  identity is said in words on the page.
- **Two `strata serve` processes on one host signed each other out** (#85): cookies ignore ports and both
  called theirs `strata_session`. The "missing or invalid session" page now says what to do.
- **"Nothing left to screen" appeared while a skipped record was still undecided**, and the counter counted
  skipped records as done (#86).
- **The hosted conflict page scrolled sideways on a narrow screen**; found by the new browser test of the
  hosted instance (#91).
- The refused PDF upload ran two sentences together (#90).
- The interactive `strata retrieve` menu printed without its key letters (`I have the file`, `open DOI in
  browser`, ...): Rich read `[f]`, `[u]`, `[n]` as markup and dropped them.
- `strata import` checked the import manifest after it had written the records, so a manifest that could not
  be recorded left a half-made import; it is now built and checked before anything is written.
- **`strata verify` did not notice a derived file that was out of date.** It checked only that the counts the
  events would produce close, never that `derived/counts.json` (or `pool.tsv`, `conflicts.tsv`, `stale.tsv`,
  `irr.json`) says what regenerating it would write, though the specification has always required it
  (`E_DERIVED_DRIFT`). It now reports the file by name and fails. Making it check showed that four commands
  left derived files wrong, each now fixed: `strata init` wrote `{}` for `irr.json` and `counts.json` (so a
  brand-new review would have failed), `strata import` left `pool.tsv` without the new records, and `strata
  dedup` and `strata fix` left it listing a merged-away record and the old title. Reviews made before this
  version can show the same drift; `strata verify --fix` repairs it.
- **`strata verify --fix` did nothing.** The flag was accepted and ignored, so it reported success whatever was
  wrong. It now regenerates the derived files that drifted (leaving them uncommitted) and says which. It does
  not yet re-link broken hash chains or truncate half-written lines; those problems are still reported and not
  repaired. `strata verify --fast` and the pre-commit hook do not check drift yet, since regenerating the views
  does not fit the two seconds that mode is allowed.
- **Every form in the web interface was refused by a real browser.** The server sent `Referrer-Policy:
  no-referrer`, under which browsers send `Origin: null` on every form post, even to the same site, and the
  `Origin` check rejected it with `invalid Origin header`. Screening decisions, adjudication, criteria edits,
  duplicate merges, extraction and risk-of-bias forms all failed in Chromium (the tests use an in-process
  client that sends no `Origin`, so none could see it). The policy is now `same-origin`, which still sends
  nothing to other sites.
- After a duplicate merge in the web interface, the committed `derived/counts.json` still showed the old
  number of duplicates removed (the command line regenerated it; the web route did not).
- The dashboard's stage table scrolled sideways at a phone's width (320 px), which the accessibility
  requirement forbids; it, and the tables on the new pages, now stack as labelled cards on a narrow screen.
- `strata import` of a file with a long name (more than about 25 characters, such as
  `medline-export-2026-10-01-final-v2.ris`) and `strata search add` for a database with a long name (such as
  the Cochrane Central Register of Controlled Trials) failed with a `ValueError` traceback *after* writing and
  staging their files, because the commit subject is limited to 72 characters and included the name. The
  subject is now shortened to fit and the full id or file name stays in the commit trailers, the import
  manifest and the stored file. Found while moving the two commands onto `strata.core.operations` (OpenSpec
  change `add-web-ui-write-surfaces`), where every uploaded file name and database name is the user's.
- Started by a path that is not on `PATH` (`/opt/venv/bin/strata ...`, or an environment that is not
  activated), `strata` made every commit fail: the hooks it triggers run `strata` by name and died with
  `exec: strata: not found`, and `strata init` left a repository with nothing committed and every file
  staged. Git is now run with the directory of the running `strata` on the end of `PATH` when `strata`
  does not already resolve, which also repairs existing repositories. The hook scripts of a new
  repository check for `strata` first: `pre-commit` and `commit-msg` block with a message naming
  `STRATA_SKIP_HOOKS=1`, as `openspec:git-integration#versioned-hooks` requires, and `post-merge` and
  `post-checkout` warn and succeed. Existing repositories keep their hook scripts
  (OpenSpec change `make-hooks-find-strata`).
- A mutating command run non-interactively without `--why` or `--why-file` exited with code 7 only
  after it had written its files, leaving the working tree dirty with nothing committed (`strata actor
  add` left `strata.toml` modified; `strata dedup` left its merges in `records/`, `events/dedup/` and
  `derived/counts.json`), which then made `strata sync` refuse. Every mutating command now checks
  first and exits with code 7 before it writes anything; a `--why` that would be rejected (stop-listed,
  too short) or an unreadable `--why-file` is refused at the same point, with a message rather than a
  traceback. Interactive runs still prompt after the work and `--no-commit` still needs no rationale.
  `strata dedup` and `strata import` skip the refusal when they have nothing to commit, so a rerun
  needs no `--why`; a usage error in another command (an unknown actor or stage) now needs one to be
  reached (OpenSpec change `refuse-missing-rationale-before-writing`).
- `decode_bytes` crashed with an uncaught `UnicodeDecodeError` on a file that
  has a valid UTF-8 byte-order mark but corrupted/truncated bytes after it,
  instead of falling through to cp1252/latin-1 like the no-BOM path already
  did — found by the new fuzz corpus within minutes of it existing.
- `strata.core.events.append_new_event`, called once per item in a loop
  (`strata import`'s one `record-add` event per row; `strata dedup`'s one
  `dedup-merge` event and `aliases.append_alias` call per auto-merge), read
  and re-parsed its entire target file on every single call, making an
  O(n)-item operation O(n^2). A 50,000-record import that used to still be
  running after five-plus minutes now completes in ~20s; 50,000-record dedup
  dropped from over 240s to ~126s. New `append_new_events` batches a run's
  worth of appends into one read plus one write per event.
- **The web interface found four defects when every screen was opened in a real browser** (`scripts/seed_review.py`
  builds the reviews; `tests/browser/test_pages_browser.py` walks them). The screening progress bar set its
  width with an inline `style=` that the Content-Security-Policy (`style-src 'self'`) blocks, so it never
  filled; it is now a native `<progress>`. The drop target's border was 1.6:1 against the page in light and
  1.9:1 in dark, under the 3:1 the specification asks for; it now uses `--border-strong`. Tables on
  `/records`, `/history`, `/adjudicate`, `/extract/<study>` and `/analysis/<id>` pushed the whole page sideways
  at 320 px (the analysis study table at 1024 px too); they now scroll inside a keyboard-focusable box. A title
  or DOI with no spaces did the same on the screening card and a record's page; words now break where they
  must. `tests/unit/test_web_static_accessibility.py` holds all four in the pull-request gate.
- **The criteria editor's Preview put the session token and the reviewer's reason in the address.** Preview was a
  GET submit of the form whose hidden `csrf_token` field is the session token, so the token (the very value the
  `HttpOnly` cookie protects) and the reason went into browser history, the address bar and `Referer`
  headers. Preview now posts, with or without JavaScript; the editor no longer reads a draft from the query
  string. Found by an agent clicking through every screen in Chrome (`docs/chrome-pass-results.md`).
- **The funnel plot's confidence-limit lines ran off the figure, and its shaded regions were bent.** The two lines
  from the apex were drawn out to the widest standard error whatever the plot's horizontal range: on the
  Quickstart review (four studies with similar effects) they ran from x = -30 to x = 630 on a 560 px figure,
  through the y axis and its label and out of the picture. The shaded significance regions beside them were kept
  inside the box by moving each far corner to the box's side, which also turned their slanted edge into a
  diagonal to the corner instead of the line |yi| = z * se. Both are now cut at the box the axes bound
  (`strata.stats.canvas.clip_polygon` and `clip_segment`), the limits are drawn as two lines rather than a
  triangle, and a region wholly outside the box is not drawn. The funnel golden files are regenerated; no other
  plot changes. Found by an agent clicking through the analysis page in Chrome
  (`docs/chrome-pass-results.md`, F13).
- **A commit for one operation no longer carries another reviewer's pending screening decisions.** A screening
  decision is written at once and committed later, in a batch of its reviewer's own, but until then it sits in its
  reviewer's event file, and every other operation stages `events/` and `derived/`. An adjudication, an import, a
  criteria change or a duplicate merge therefore committed other reviewers' screening files, with the operator as
  author and the operation as subject. On a hosted instance that put a member's decisions under another member's
  name, against `openspec:hosted-deployment#commit-attribution`. Now each reviewer's pending decisions are committed
  first, as a batch of their own under their own identity, before the web layer handles any request that is not
  itself a screening one and before any command-line command that commits; a safety net at every commit site does the
  same for a decision recorded in between. A hosted instance also finds pending decisions on disk, not only the ones
  it noted. `commit_screening_batch` moved from `strata.hosted.syncloop` to the new `strata.core.screen_batches`.
