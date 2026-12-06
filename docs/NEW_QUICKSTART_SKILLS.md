# New Quickstart Skills 

# Goal
The greenfield skills pipeline flow is a set of skills executed in a particular order, with the goal of creating a totally new AI Quickstart

# What skills make up this flow?

```mermaid
flowchart TB
    Input["User input<br/>(idea, document, or hello)"]

    D["1. rh-qs-discovery<br/>Ideation → interview → PRD"]
    A["2. rh-qs-architect<br/>PRD → tech mapping → design"]
    Sec["2b. rh-qs-secure<br/>Security considerations"]
    Repo["Repo from template<br/>(created by hand)"]
    I["3. rh-qs-implement<br/>Design → working app + chart"]
    VB["3b. rh-qs-verify-build<br/>Local build verification"]
    Dep["4. rh-qs-deploy<br/>Helm + Makefile deploy"]
    T["4b. rh-qs-test-suite<br/>GitHub Actions CI/E2E"]
    VD["4c. rh-qs-verify-deploy<br/>On-cluster verification"]
    Doc["5. rh-qs-document<br/>README after verified deploy"]
    Sh["6. rh-qs-ship<br/>Docs → PR → announce"]

    Input --> D
    D -->|"PRD<br/>.rhoai-qs/&lt;slug&gt;/.qs-factory/prds/prd.md"| A
    A --> Sec
    Sec -->|"Architecture spec + diagram<br/>.rhoai-qs/&lt;slug&gt;/.qs-factory/designs/"| I
    Repo --> I
    I -->|"Working app"| VB
    VB --> Dep
    Dep --> T
    T --> VD
    Dep --> VD
    VD -->|"verify-deploy report"| Doc
    Doc -->|"README.md + catalog metadata"| Sh
    Sh -->|"PR URL + blog draft"| Review["Human review"]
```

| Stage | Skill | Output | Location |
|-------|-------|--------|----------|
| 1 | rh-qs-discovery | `.rhoai-qs/<slug>/.qs-factory/prds/prd.md` | `core/skills/rh-qs-discovery/` |
| 2 | rh-qs-architect | `.rhoai-qs/<slug>/.qs-factory/designs/architecture-spec.yaml` | `core/skills/rh-qs-architect/` |
| 2b | rh-qs-secure | Security guidance during architecture | `core/skills/rh-qs-secure/` |
| 3 | rh-qs-implement | Application packages, contracts, tests, the whole Helm surface | `core/skills/rh-qs-implement/` |
| 3b | rh-qs-verify-build | Local build verified | `core/skills/rh-qs-verify-build/` |
| 4 | rh-qs-deploy | Helm install path on a cluster | `core/skills/rh-qs-deploy/` |
| 4b | rh-qs-test-suite | GitHub Actions (PR/E2E/nightly) — **all CI** | `core/skills/rh-qs-test-suite/` |
| 4c | rh-qs-verify-deploy | `.rhoai-qs/<slug>/.qs-factory/reports/verify-deploy-*.md` | `core/skills/rh-qs-verify-deploy/` |
| 5 | rh-qs-document | README.md + docs/ | `core/skills/rh-qs-document/` |
| 6 | rh-qs-ship | PR URL + blog draft | `core/skills/rh-qs-ship/` |

**`rh-qs-scaffold` is no longer part of the flow.** The quickstart repository is created from
[ai-quickstart-template](https://github.com/rh-ai-quickstart/ai-quickstart-template) by hand and
cloned into `.rhoai-qs/<slug>/`; `rh-qs-implement` absorbs the repo bootstrap the template does not
ship (`.gitignore`, Makefile, workspace and lint configuration). Repository configuration — branch
protection, CODEOWNERS, PR template — is also done by hand: **no skill makes `gh` API calls to
configure a repo.**

**CI arrives only with `rh-qs-test-suite`.** `rh-qs-implement` writes nothing under `.github/`, so
between implement finishing and test-suite running the repo has green local gates and no CI. The
gates implement runs locally are the same commands test-suite wires up.

**Overlap to resolve:** `rh-qs-implement` Phase 6 now authors the full Helm surface, which duplicates
`rh-qs-deploy` steps 1–9. `rh-qs-deploy` is left untouched for now; its remaining unique value is the
on-cluster install. Decide its fate after implement has had a real run.

**Maintenance (any time):** `rh-qs-bump-versions` — dependency and chart version updates.

# Flow

When using the skills please start with the `rh-qs-discovery` and the skills will lead you to the next step in the process.
Some steps like 1–3 need to be done in order because the data needs to be in place before the next skill runs. `rh-qs-implement` additionally requires the quickstart repo to already be cloned into `.rhoai-qs/<slug>/`.

**Documentation comes after deploy verification** — do not run `rh-qs-document` until `rh-qs-verify-deploy` passes.

**Cluster access:** agents use Helm/Makefile only — no raw `oc`/`kubectl`. See `rh-qs-secure`.

## Where Everything Lives

Every skill above runs inside the `quickstart-factory` repo. Everything for a quickstart — pipeline state, PRD, design, blog drafts, reports, **and its application code** — lives together under `quickstart-factory/.rhoai-qs/<slug>/`, namespaced by quickstart slug. Starting at stage 3, that folder is also the working directory of a real, separate GitHub repo (`rh-ai-quickstart/<slug>`), cloned there from the org template — it's a distinct git repository with its own remote and history, just nested inside `.rhoai-qs/<slug>/` rather than sitting next to it.

Because each skill typically runs in a fresh, separate chat session, and `.rhoai-qs/` can hold data for many quickstarts at once, **every skill resolves which quickstart it's working on before doing anything else**, via the `validation-skill` subagent (Phase 0). See [pipeline-convention.md](foundation/pipeline-convention.md) and [validation-skill-template.md](foundation/validation-skill-template.md).
