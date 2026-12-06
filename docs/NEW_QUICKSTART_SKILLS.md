# New Quickstart Skills

# Goal

The greenfield pipeline creates a new AI Quickstart through a sequence of focused skills, with human review at the key decision points.

# What skills make up this flow?

```mermaid
flowchart TB
    Input["User input<br/>(idea or document)"]
    Discovery["1. rh-qs-discovery<br/>Ideation → interview → PRD + template repo"]
    Architect["2. rh-qs-architect<br/>PRD → technology mapping → design"]
    Secure["2b. rh-qs-secure<br/>Security guidance"]
    Implement["3. rh-qs-implement<br/>Design → app, tests, and Helm surface"]
    Debug["4. rh-qs-debug-and-deploy<br/>OpenShift deployment and E2E verification"]
    CI["5. rh-qs-test-suite<br/>GitHub Actions CI/E2E"]
    Document["6. rh-qs-document<br/>README and catalog metadata"]
    Ship["7. rh-qs-ship<br/>Publication PR and announcement"]

    Input --> Discovery
    Discovery -->|"PRD"| Architect
    Architect --> Secure
    Secure -->|"Architecture spec + diagram"| Implement
    Implement -->|"Green local gates"| Debug
    Debug -->|"Healthy deploy state"| CI
    CI -->|"Green workflows"| Document
    Document -->|"README + catalog metadata"| Ship
    Ship --> Review["Human review"]
```

| Stage | Skill | Output | Location |
|-------|-------|--------|----------|
| 1 | rh-qs-discovery | PRD and local repository seeded from the template | `core/skills/rh-qs-discovery/` |
| 2 | rh-qs-architect | Architecture spec and diagram | `core/skills/rh-qs-architect/` |
| 2b | rh-qs-secure | Security guidance for architecture and implementation | `core/skills/rh-qs-secure/` |
| 3 | rh-qs-implement | Application packages, contracts, tests, repo bootstrap, and the complete Helm surface | `core/skills/rh-qs-implement/` |
| 4 | rh-qs-debug-and-deploy | Healthy OpenShift deployment and E2E evidence | `core/skills/rh-qs-debug-and-deploy/` |
| 5 | rh-qs-test-suite | GitHub Actions workflows for PR checks, E2E, evaluations, publishing, and nightly runs | `core/skills/rh-qs-test-suite/` |
| 6 | rh-qs-document | README and catalog documentation based on the verified deployment | `core/skills/rh-qs-document/` |
| 7 | rh-qs-ship | Publication PR and announcement draft | `core/skills/rh-qs-ship/` |

`rh-qs-discovery` seeds the repository from [ai-quickstart-template](https://github.com/rh-ai-quickstart/ai-quickstart-template). `rh-qs-implement` adds the repository bootstrap the template does not ship, including `.gitignore`, the Makefile, workspace configuration, and lint configuration. Repository configuration such as branch protection, CODEOWNERS, and the PR template is handled by humans.

CI arrives with `rh-qs-test-suite`. `rh-qs-implement` writes no `.github/` content, so the repository has green local gates but no CI until the test-suite stage runs.

**Maintenance (any time):** `rh-qs-bump-versions` for dependency and chart updates, `rh-qs-minio-conversion` for storage migration, and `qs-extract-knowledge` for knowledge-base extraction.

# Flow

Start with `rh-qs-discovery`; each completed skill hands off the artifacts the next skill needs. Stages 1–3 must run in order because each consumes the previous stage's approved artifacts.

Documentation comes after deployment verification. Do not run `rh-qs-document` until `rh-qs-debug-and-deploy` reports a healthy deployment.

Routine cluster work uses Helm and Makefile targets. `rh-qs-debug-and-deploy` is the only exemption that may use direct cluster commands while diagnosing a deployment.

## Where Everything Lives

Everything for a quickstart — pipeline state, PRD, design, reports, and application code — lives under `quickstart-factory/.rhoai-qs/<slug>/`. The folder is also the root of a real, separate Git repository with its own remote and history.

Because each skill typically runs in a fresh chat and `.rhoai-qs/` can contain multiple quickstarts, every non-entry-point skill resolves the slug through its `validation-skill` subagent before doing anything else. See [pipeline-convention.md](foundation/pipeline-convention.md) and [validation-skill-template.md](foundation/validation-skill-template.md).
