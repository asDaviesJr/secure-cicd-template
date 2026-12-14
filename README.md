# secure-cicd-template

Reusable GitHub Actions workflows that add secret scanning, static analysis, vulnerability and misconfiguration scanning, and SBOM generation to any repository with a few lines of YAML. It also includes an example deploy to AWS that uses GitHub OIDC instead of stored keys, a small example app that the workflows run against, and Terraform for the AWS side.

## Controls

| Control | What it catches | Workflow | Why it matters |
|---|---|---|---|
| Secret scanning | API keys, tokens, private keys and passwords committed anywhere in git history | `reusable-secrets.yml` (gitleaks) | A secret pushed once stays in history after it is deleted from the working tree. |
| Static analysis (SAST) | Injection, unsafe deserialization, weak crypto, insecure Dockerfile and workflow patterns | `reusable-semgrep.yml` (Semgrep) | Finds bug classes in source code before the code runs. Results go to the code scanning tab as SARIF. |
| Dependency vulnerabilities | Known CVEs in language packages declared in the repository | `reusable-trivy.yml` (Trivy filesystem scan) | Most application code is third-party code. |
| Misconfiguration | Insecure Terraform and Dockerfile settings (for example a root container user, a public bucket) | `reusable-trivy.yml` (Trivy filesystem scan) | Infrastructure mistakes are found in review instead of in a running account. |
| Container image scanning | Known CVEs in OS packages and libraries inside the built image | `reusable-trivy.yml` (Trivy image scan) | The base image brings many packages the application never declares. |
| SBOM | Not a check: a record of every component, in SPDX and CycloneDX JSON, scanned again with `trivy sbom` | `reusable-sbom.yml` (Syft) | When a new CVE is published, an SBOM answers "are we affected" without rebuilding. |
| Workflow linting | Syntax errors, bad expressions, shell bugs in `run:` blocks | `ci.yml` (actionlint) | Catches broken or unsafe workflow code before it merges. |
| Keyless deploy | Not a check: removes long-lived AWS keys from GitHub | `reusable-aws-oidc-deploy.yml` | Credentials are issued per job, expire in 15 minutes, and only `main` of this repository can get them. |
| Pinned dependencies | A compromised or moved tag of an action, tool or base image | Every workflow, the Dockerfile, `requirements-dev.txt` | A tag can be repointed; a commit SHA, digest or hash cannot. |
| Dependency updates | Pins that fall behind security fixes | `.github/dependabot.yml` | Pinning without updates trades one risk for another. |
| Local pre-commit hook | Secrets in staged changes, before they reach a commit | `scripts/pre-commit` | Cheaper to stop a secret before it is pushed than to rotate it after. |

Every workflow also sets:

- Top-level `permissions: contents: read`, widened per job only where needed (`security-events: write` for SARIF upload, `id-token: write` for OIDC).
- `persist-credentials: false` on every checkout, so the job token is not left in `.git/config` for later steps.
- Every action pinned to a full commit SHA with a `# vX.Y.Z` comment.
- `timeout-minutes` on every job that runs steps.
- Workflow inputs passed to shell steps through `env:` variables, never interpolated into the script text, to avoid script injection.

## Pipeline

```mermaid
flowchart LR
    trigger["Push to main, pull request,<br/>weekly schedule"]:::event --> ci["ci.yml"]:::caller
    ci --> lint["actionlint +<br/>example app tests"]:::check
    ci --> secrets["Secrets<br/>gitleaks, full history"]:::check
    ci --> sast["SAST<br/>Semgrep"]:::check
    ci --> trivy["Trivy<br/>filesystem + image"]:::check
    ci --> sbom["SBOM<br/>Syft + trivy sbom"]:::check
    sast --> alerts[("Code scanning<br/>alerts")]:::output
    sbom --> artifacts[("SBOM<br/>artifacts")]:::output

    manual["Manual run<br/>deploy.yml"]:::event --> gate{"AWS_ROLE_ARN set<br/>and branch is main?"}:::gate
    gate -- no --> skipped["All jobs skipped"]:::output
    gate -- yes --> prescan["Trivy image scan"]:::check
    prescan --> deploy["OIDC deploy<br/>push image to ECR"]:::deploy

    classDef event fill:#e0e7ff,stroke:#3730a3,color:#1f1f1f
    classDef caller fill:#f3f4f6,stroke:#374151,color:#1f1f1f
    classDef check fill:#dcfce7,stroke:#166534,color:#1f1f1f
    classDef output fill:#fef9c3,stroke:#854d0e,color:#1f1f1f
    classDef gate fill:#fae8ff,stroke:#86198f,color:#1f1f1f
    classDef deploy fill:#ffedd5,stroke:#9a3412,color:#1f1f1f
```

## OIDC deploy

The deploy job asks GitHub for a signed identity token and trades it with AWS STS for credentials that last 15 minutes. No AWS key is stored in GitHub.

```mermaid
sequenceDiagram
    autonumber
    participant R as GitHub runner (deploy job)
    participant G as GitHub OIDC provider
    participant S as AWS STS
    participant E as Amazon ECR
    R->>G: Request ID token, audience sts.amazonaws.com
    G-->>R: Signed JWT, sub = repo:owner/repo:ref:refs/heads/main
    R->>S: AssumeRoleWithWebIdentity(role ARN, JWT)
    S->>S: Check signature, aud and sub against the role trust policy
    S-->>R: Short-lived credentials (900 seconds)
    R->>E: GetAuthorizationToken, then push image tagged with the commit SHA
    E-->>R: Image digest
```

The trust policy in `infra/oidc` accepts only tokens whose `aud` is `sts.amazonaws.com` and whose `sub` is exactly `repo:asDaviesJr/secure-cicd-template:ref:refs/heads/main`. A pull request, another branch, a tag or a fork gets a different `sub` and cannot assume the role.

## Supply-chain hardening

```mermaid
flowchart TB
    subgraph pinned["Everything CI runs is fixed in the repository"]
        actions["Actions pinned to a full commit SHA<br/>with a # vX.Y.Z comment"]:::pin
        binaries["gitleaks, Trivy, Syft, actionlint:<br/>fixed version, sha256sum --check before use"]:::pin
        semgrep["Semgrep: pip install semgrep==1.180.0"]:::pin
        image["Base image pinned by digest"]:::pin
        pydeps["Test dependencies:<br/>pip install --require-hashes"]:::pin
    end
    bot["Dependabot<br/>weekly, 7-day cooldown"]:::bot
    bot -- "PR: new SHA and comment" --> actions
    bot -- "PR: new digest" --> image
    bot -- "PR: new versions and hashes" --> pydeps
    human["Maintainer<br/>manual update"]:::manual
    human -- "new version and checksum<br/>from the release checksums file" --> binaries
    human -- "new version" --> semgrep
    pinned --> ci["CI runs every check on the update PR"]:::check
    ci --> merge["Review and merge"]:::check

    classDef pin fill:#dbeafe,stroke:#1e40af,color:#1f1f1f
    classDef bot fill:#dcfce7,stroke:#166534,color:#1f1f1f
    classDef manual fill:#ffedd5,stroke:#9a3412,color:#1f1f1f
    classDef check fill:#f3f4f6,stroke:#374151,color:#1f1f1f
    style pinned fill:#f8fafc,stroke:#64748b,color:#1f1f1f
```

## Repository layout

```
.github/
  dependabot.yml                     updates for actions, pip, docker, terraform
  workflows/
    reusable-secrets.yml             gitleaks over full git history
    reusable-semgrep.yml             Semgrep SAST, SARIF upload (optional)
    reusable-trivy.yml               Trivy filesystem scan, optional image build and scan
    reusable-sbom.yml                Syft SBOM (SPDX + CycloneDX), optional trivy sbom scan
    reusable-aws-oidc-deploy.yml     example deploy: build and push to ECR with OIDC
    ci.yml                           this repository's CI, calls the reusable workflows
    deploy.yml                       manual example deploy, skipped without AWS_ROLE_ARN
examples/app/                        stdlib-only Python HTTP service, tests, Dockerfile
infra/oidc/                          Terraform: GitHub OIDC provider, IAM role, ECR repository
scripts/                             pre-commit secret hook and installer
```

## How to use it in your repo

Reference the workflows from your own repository, pinned to a commit SHA of this repository (not a branch or tag). Replace `<commit-sha>` with a full 40-character SHA.

```yaml
# .github/workflows/security.yml in your repository
name: Security

on:
  push:
    branches: [main]
  pull_request:
  schedule:
    - cron: "0 6 * * 1"

permissions:
  contents: read

jobs:
  secrets:
    uses: asDaviesJr/secure-cicd-template/.github/workflows/reusable-secrets.yml@<commit-sha>
    permissions:
      contents: read

  semgrep:
    uses: asDaviesJr/secure-cicd-template/.github/workflows/reusable-semgrep.yml@<commit-sha>
    permissions:
      contents: read
      security-events: write
      actions: read
    with:
      # Set to false for a private repository without GitHub Advanced Security.
      upload-sarif: true

  trivy:
    uses: asDaviesJr/secure-cicd-template/.github/workflows/reusable-trivy.yml@<commit-sha>
    permissions:
      contents: read
    with:
      severity: HIGH,CRITICAL
      dockerfile: Dockerfile        # omit to skip the image build and scan

  sbom:
    uses: asDaviesJr/secure-cicd-template/.github/workflows/reusable-sbom.yml@<commit-sha>
    permissions:
      contents: read
```

A called workflow can never have more permissions than the calling job grants, and GitHub checks this before the run starts. The `semgrep` job must grant `security-events: write` and `actions: read` even when `upload-sarif` is false.

### Inputs

| Workflow | Input | Default | Meaning |
|---|---|---|---|
| `reusable-secrets.yml` | (none) | | Scans full history. A `.gitleaks.toml` at the repository root is used if present. |
| `reusable-semgrep.yml` | `rulesets` | `p/default p/python p/dockerfile p/github-actions p/secrets` | Space-separated Semgrep configs. |
| | `upload-sarif` | `true` | Upload results to code scanning. The SARIF file is always kept as a workflow artifact. |
| | `python-version` | `3.13` | Python used to run Semgrep. |
| `reusable-trivy.yml` | `scan-path` | `.` | Path for the filesystem scan. |
| | `severity` | `HIGH,CRITICAL` | Severities that fail the job (`--exit-code 1`). |
| | `ignore-unfixed` | `false` | Skip vulnerabilities with no fixed version. |
| | `image` | empty | Image to scan, or the local tag when building from `dockerfile`. |
| | `dockerfile` | empty | Dockerfile to build and scan. |
| | `build-context` | directory of `dockerfile` | Docker build context. |
| `reusable-sbom.yml` | `target` | `dir:.` | Any Syft source, for example `registry:ghcr.io/owner/app:tag`. |
| | `artifact-name` | `sbom` | Name of the uploaded artifact. |
| | `scan-sbom` | `true` | Scan the SBOM with `trivy sbom`. |
| | `fail-on-findings` | `true` | Fail when the SBOM scan finds `severity` vulnerabilities. |
| | `severity` | `HIGH,CRITICAL` | Severities reported by the SBOM scan. |
| `reusable-aws-oidc-deploy.yml` | `role-arn` | required | IAM role to assume. The job is skipped when this is empty. |
| | `aws-region` | `us-east-1` | Region of the ECR repository. |
| | `ecr-repository` | required | Existing ECR repository name. |
| | `dockerfile`, `build-context` | `examples/app/Dockerfile`, `examples/app` | What to build. |

Why the Semgrep default is not `--config auto`: Semgrep refuses `--config auto` when metrics are turned off (`Cannot create auto config when metrics are off`), and these workflows always pass `--metrics=off`. The default list above is a set of public Semgrep Registry rulesets that run without metrics or a login.

### Local pre-commit hook

```sh
./scripts/install-hooks.sh
```

This copies `scripts/pre-commit` into `.git/hooks/`. Before each commit it scans staged changes with gitleaks, or with `trivy fs --scanners secret` if gitleaks is not installed. It refuses the commit if neither tool is installed.

## How to set up the OIDC role

The Terraform in `infra/oidc/` creates:

- The GitHub OIDC identity provider (`token.actions.githubusercontent.com`, client ID `sts.amazonaws.com`). Set `create_oidc_provider = false` if your account already has one; an account can have only one provider per URL.
- An IAM role that trusts only `repo:<owner>/<repo>:ref:refs/heads/main` with audience `sts.amazonaws.com`, maximum session one hour.
- An inline policy that allows `ecr:GetAuthorizationToken` (this action cannot be scoped to a resource) and push actions on one ECR repository only.
- The ECR repository: immutable tags, scan on push, AES-256 encryption, a lifecycle rule that keeps the 10 most recent images.

```sh
cd infra/oidc
cp terraform.tfvars.example terraform.tfvars   # set github_owner, region, names
terraform init
terraform plan
terraform apply
terraform output role_arn
```

Then, in the GitHub repository, open Settings > Secrets and variables > Actions > Variables and add:

| Variable | Value |
|---|---|
| `AWS_ROLE_ARN` | the `role_arn` output (required; without it the deploy workflow skips) |
| `AWS_REGION` | optional, default `us-east-1` |
| `ECR_REPOSITORY` | optional, default `secure-cicd-template-app` |

The role ARN is not a secret, so it is stored as a variable. Run the deploy from the Actions tab: Deploy (example) > Run workflow, on `main`. For more control, add a GitHub environment with required reviewers and restrict the trust policy `sub` to `repo:<owner>/<repo>:environment:<name>`.

The Terraform in this repository was checked with `terraform fmt`, `terraform init -backend=false` and `terraform validate`. It has not been planned or applied.

## Cost

- GitHub Actions: standard GitHub-hosted runners are free for public repositories. In a private repository, these workflows use the account's included minutes.
- AWS OIDC provider and IAM role: no charge.
- If you deploy: ECR charges for image storage (private repositories, per GB-month) and for data transfer out of AWS. The example image is small and the lifecycle rule keeps at most 10 images. Basic scan on push has no additional charge. Check the current Amazon ECR pricing page for your region.
- The workflows download Trivy's vulnerability database and Semgrep rules on each run. These downloads are free.

## Teardown

1. Delete the repository variables `AWS_ROLE_ARN`, `AWS_REGION` and `ECR_REPOSITORY`.
2. Destroy the AWS resources:

   ```sh
   cd infra/oidc
   terraform destroy
   ```

   With the default `ecr_force_delete = true`, this deletes the ECR repository and every image in it. If you set it to false, delete the images first (`aws ecr batch-delete-image` or the console). If you set `create_oidc_provider = false`, the existing OIDC provider is left in place.

## Known findings and accepted exceptions

- Image scan uses `ignore-unfixed: true` in this repository's `ci.yml` and `deploy.yml`. On the pinned `python:3.13-slim` digest, Trivy reports HIGH vulnerabilities in Debian packages (for example `ncurses`, `util-linux`, `perl-base`) whose status is "affected" or "fix deferred": no fixed package exists to install. Fixable OS packages are updated at build time by `apt-get upgrade` in the Dockerfile, and pip with its vendored libraries is removed from the image. The reusable workflow's own default is `false`.
- Trivy misconfiguration check AWS-0033 (LOW) for the ECR repository: images are encrypted with AES-256 (AWS managed) rather than a customer managed KMS key. A KMS key adds a monthly cost and is not needed for this example. LOW is below the `HIGH,CRITICAL` threshold.

## Limits: what these controls do not catch

- Logic and authorization bugs, business-logic flaws and anything that only shows at runtime. There is no DAST, fuzzing or runtime monitoring here.
- Semgrep open source rules are pattern based and mostly analyze one file at a time. Rules that need cross-file data flow are not included.
- Trivy and `trivy sbom` find only publicly known vulnerabilities that are in Trivy's database at scan time. With `ignore-unfixed`, known but unpatched issues pass.
- Trivy's pip scanner reads files named `requirements.txt`. Other names, such as `examples/app/requirements-dev.txt`, are not scanned by the filesystem scan. Those test-only dependencies are pinned with hashes and updated by Dependabot.
- gitleaks finds secrets that match its rules or entropy checks. Custom formats can be missed. A secret found in history has already been exposed and must be rotated; removing it from the code is not enough.
- Pinning to a SHA stops a tag from being moved to new code, but it does not prove the pinned code is safe. Pinned actions can also download other software at run time (for example `setup-python` downloads a Python build, Trivy downloads its database).
- Checksums confirm that a downloaded binary matches the checksum recorded in the workflow. They do not verify a release signature. Adding signature verification (for example with cosign where the project publishes signatures) would close that gap.
- Dependabot does not update the Semgrep version or the tool binaries and checksums, because they are in `run:` scripts. Update those by hand from each project's release page and checksums file.
- In `deploy.yml`, the scan job and the deploy job each build the image. The pushed image is rebuilt from the same commit, not the exact bytes that were scanned, and `apt-get upgrade` can make two builds differ. ECR scan on push scans the pushed image.
- The `dir:.` SBOM lists what is declared in the repository. It does not list the OS packages inside the container image; use `target: registry:<image>` for that.
- None of this blocks a merge on its own. Make the checks required in branch protection or a ruleset.

## Status

- The deploy workflow is an example. It has not been run against a real AWS account.
- Checked locally before the first commit: actionlint on all workflows (no findings), the example app tests with pytest, `terraform validate`, Semgrep and Trivy scans of the repository, and rendering of each Mermaid diagram.
- The example app image was not built locally (Docker was not running), so the Dockerfile and the image scan have not been exercised yet. The first CI run builds and scans it.

## License

MIT. See [LICENSE](LICENSE).
