# Contributing

**Edit the [catalog tables](README.md) and open a pull request.** Small corrections, better
sources, new projects, and release updates are welcome. No generated data,
special tooling, or build step is required. If you have evidence but are unsure
how to classify it, open an issue.

## Evidence checklist

1. Link the open-source project, name the upstream component, and identify its
   language and package ecosystem or runtime. Do not use a browser or
   application version as a substitute for its cryptographic backend's version.
2. Give the first supporting release for each feature, not a later snapshot.
   Split rows or label separate milestones for different algorithms, parameter
   sets, defaults, and backend combinations. Use **Unknown** when the first
   release is unverified; mention later supporting releases only as evidence.
   Label prereleases, yanked versions, and commits explicitly. Use publication
   order for backports: a lower version number may have shipped later.
3. Give exact algorithm names, parameter sets, and protocol groups. Keep
   final standards distinct from Kyber, Dilithium, and SPHINCS+.
4. Cite primary sources for both the version and the algorithm or integration:
   release notes, versioned docs, tagged source, or upstream tests. Prefer
   tagged/commit permalinks to moving default-branch links. A named algorithm
   or API declaration alone does not establish a working backend. If a README
   still cites a draft, check the implementation and test vectors in that same
   release before classifying it.
5. State scope and relevant experimental status, backend/build requirements,
   defaults, and limitations. Distinguish key exchange from authentication.
6. Add a `YYYY-MM-DD` checked date. Use **Not established** for uncertainty;
   never turn missing evidence into a claim of non-support.

For a distribution default, record the exact package or image, architecture,
loaded backend and active policy. Include what the stock client negotiated
with the peer and what changed when you varied a single setting. Record any
certificate verification result separately.

Keep projects alphabetical within each table and cells concise. Escape literal
pipes as `\|`. Record removals and affected version ranges instead of assuming
support continues indefinitely. Update the overall catalog review date only
after reviewing the catalog as a whole.

## Copyable row templates

Library or runtime:

```markdown
| [Project](UPSTREAM_URL) | Language / ecosystem | X.Y.Z for stated features, or Unknown | ML-KEM coverage or Not established | ML-DSA coverage or Not established | SLH-DSA coverage or Not established | API/backend; limitations. | [Release](RELEASE_URL), [Docs](VERSIONED_DOCS_URL) | YYYY-MM-DD |
```

Protocol integration:

```markdown
| [Project](UPSTREAM_URL) | Language / ecosystem | X.Y.Z for stated feature, or Unknown | Exact algorithm/group | Scope; default or opt-in; backend; authentication caveats. | [Release](RELEASE_URL), [Docs](VERSIONED_DOCS_URL) | YYYY-MM-DD |
```

Replace every placeholder. Before submitting, preview the Markdown, check
links, and explain the evidence and any remaining uncertainty in the PR.
For an issue, include the same fields: project, language/ecosystem, version,
algorithms, scope, primary sources, limitations, and date checked.

## Contributing security evidence

The [security evidence register](README.md#security-evidence) is optional.
It describes public artifacts, not which projects to trust. Use one row per
report, proof, or certificate. Give the reviewed version, commit or protocol
change; what it covers and excludes; the reviewer or issuer; and the date of
the evidence (or `Checked YYYY-MM-DD` for an undated source). Link the actual
report or policy when public; label a project announcement as such if that
is all that is public. Do not equate funding, adoption, or passing tests with
an independent audit.

Use one of: `Independent code audit`, `Protocol-design review`, `Formal
verification`, `Algorithm validation (CAVP)`, `Module validation (CMVP)`,
or `Self-review`. Label the author's own review as such; for a validation,
identify the module or algorithm certificate, not just the library brand.

- **Feature-specific evidence:** Copy the project label and **one primary-source
  URL unique to its intended release row for that project**. Use these as the
  component link in the evidence table. Pages uses this pair to attach the
  evidence only to that record; a missing or ambiguous match fails the build.
  The source in the **last** column is the assessment, not the row selector.
- **Project history:** Use the project's own link in the first column. Use this
  table if the work predates the feature or doesn't establish coverage of it.
  Historical entries appear only in the register. A wrapper, sibling crate,
  protocol integration or newer version does not inherit a backend's review.

```markdown
| [Project](URL_FROM_RELEASE_ROW) | Protocol-design review | Version and exact protocol change; exclusions. | Named reviewer | YYYY-MM-DD | [Report or project announcement](PUBLIC_SOURCE_URL) |
```

## Local preview

GitHub Pages builds its searchable catalog directly from the root README when
changes reach `main`. Edit the Markdown tables, not a separate website dataset.
To preview a site change locally with Python 3.10+, install
`python -m pip install -r web/requirements.txt` in a virtual environment, then
run `python web/build.py` and open `dist/index.html`. The generated `dist/`
is not committed. The deployment workflow uses **Settings → Pages → GitHub Actions**.

### Catalog JSON

The build writes `dist/catalog.json` and publishes its
[JSON Schema](web/catalog.schema.json) alongside it at `/catalog.schema.json`.
The schema uses Draft 2020-12 and describes the version 1 snapshot. To test it
locally, serve the built directory and query the snapshot from a second terminal.

```sh
python web/build.py
python -m http.server 8000 --bind 127.0.0.1 --directory dist
```

```sh
curl -fsS http://127.0.0.1:8000/catalog.json |
  jq '.records[] | select(.project == "OpenSSL")'
```

The snapshot includes its schema version, catalog review date and notice,
collections, release records with source links and checked dates, and separate
project security history.

## Release checks

For a periodic release check, copy [the 7 December publisher baseline](evidence/publisher-versions-2026-12-07.json) once to a writable path. Run `python web/review.py releases --publisher-state /path/to/seen.json` in the preview environment with curl and an authenticated GitHub CLI. To check only the publisher indexes, add `--publishers-only`. A new state file starts with the versions visible on its first run.

The CSV lists dated GitHub releases and newly observed versions from 22 publisher indexes covering 19 projects. These include NuGet and Maven artifacts, Go toolchain downloads and module versions, and the individual RustCrypto crates in the catalog. Browser coverage includes recent Linux Chrome Stable builds and Firefox major and maintenance releases. The JDK source covers archived OpenJDK GA binaries. The checker also reads platform and security tags from the Android build table, numbered NSS RTM releases from Mozilla’s archive, and Nettle source tarballs from GNU. For GnuTLS it checks the source tarballs in each numbered release series. Each publisher row links to the index that supplied it. If any lookup fails, the checker saves first observations for indexes it reached. It advances existing baselines only after a successful run, so the retry reports their new versions again. Check the release evidence before changing a catalog row.

To compare a cryptography research snapshot, run
`python web/review.py align /path/to/integration/map.sqlite`. The CSV retains
the original observation, build scope, repository role and source pointer. A
repository match can refer to a provider shared by several applications.

## Assisted discovery

The [`pqc-discovery` agent skill](.github/skills/pqc-discovery/SKILL.md) searches
GitHub and selected web feeds for new projects, new milestones and coverage gaps
that can be promoted. It researches each candidate against this checklist and
only proposes projects whose PQC code is released under an OSI-approved
open-source license. It asks for approval one candidate at a time before
editing `README.md`.
Candidates skipped permanently are recorded in its `seen.json` file so later
runs skip them. Its proposals are a starting point. Review the evidence and the
diff as you would any other contribution.

## Running the probes

The handshake probes run against local peers. Run `ruby scripts/probe_net_http.rb`
with the Ruby installation to check. The probe requires ruby/openssl with
`SSLContext#groups=` and `SSLSocket#group`, and libssl with support for
`X25519MLKEM768`. The catalog measurement used openssl gem 4.0.2. To repeat the reqwest comparison, download the
[0.13.5 crate](https://static.crates.io/crates/reqwest/reqwest-0.13.5.crate)
and run `python3 scripts/probe_reqwest.py reqwest-0.13.5.crate` with Cargo,
Python 3.12+ and an OpenSSL CLI with hybrid-group and trace support. The probe
checks the archive digest and builds its published lockfile twice.

For a published jose 6.x package, run
`node scripts/probe_jose.mjs /path/to/unpacked/package`. The probe checks all
three ML-DSA parameter sets with the selected Node runtime.

To check a Java provider, compile `scripts/ProviderSigning.java` in a scratch directory
with `javac --release 8 -d "$probe_dir" scripts/ProviderSigning.java` after setting
`probe_dir=$(mktemp -d)`. Run `/path/to/jre/bin/java -cp "$probe_dir" ProviderSigning` with the target runtime.
A `verified` result requires accepting the original message and rejecting a
changed one. The output also names the provider used for each operation.

On the macOS arm64 Semeru Open Edition 17.0.16+8 JRE, run the stock command first.
Then register OpenJCEPlus for a second run with an additional security properties file.
Set `JRE_JAVA` to the path of that JRE's `bin/java`.

```sh
printf '%s\n' 'security.provider.14=OpenJCEPlus' > "$probe_dir/semeru.security"
"$JRE_JAVA" -Djava.security.properties="$probe_dir/semeru.security" -cp "$probe_dir" ProviderSigning
```

To repeat the packaging comparisons, use Python 3.15+ with an OpenSSL CLI.
Run `python3 scripts/probe_rpm_curl.py` with Docker to replay the five pinned
images, or pass new Fedora or UBI minimal image digests as arguments. The
script changes the policy only inside disposable containers. For the macOS
comparison, run `python3 scripts/probe_docker_clients.py` with Docker Desktop
installed and Go available to read the binaries’ build settings. The two
clients send read-only requests to a local test peer.

Run `python3 scripts/probe_git_curl.py alpine:3.25 archlinux:base` to check the current
Git and curl packages in both distributions. The script installs them in disposable x86_64
containers and prints the package versions and the group the loopback server selected for each client.

To repeat the Debian backports and Cargo fetches with current Debian packages, run the following from the repository root. The probe installs the backport after measuring the stable clients. It prints the package changes and the TLS group for each successful request.

```sh
docker build --no-cache --platform linux/arm64 -t pq-debian-transports -f scripts/debian-transports.Dockerfile scripts
docker run --rm --platform linux/arm64 pq-debian-transports
```

For SUSE, run `sh scripts/probe_suse_ssh.sh` as root in a disposable SLE BCI container with the recorded SSH packages installed. The probe prints the negotiated exchange and host key algorithm for each authenticated session. [Image and RPMs](evidence/suse-openssh.json)

To compare Go module routes using the Debian packages available at build time, use the following commands.

```sh
docker build --no-cache --platform linux/arm64 -t pq-go-modules -f scripts/go-modules.Dockerfile scripts
docker run --rm --platform linux/arm64 --network none pq-go-modules
```

The probe serves the module locally with the public checksum database disabled. For Deno, run `python3.15 scripts/probe_deno_tls.py /path/to/deno` with an OpenSSL CLI and Python linked to an OpenSSL build that supports the hybrid group. To recheck Debian archive signing, run `python3 scripts/probe_debian_archive.py` with Docker, curl, gpg and gpgv installed. It fetches current release metadata and checks each suite in a disposable arm64 container.

Run `python3 scripts/probe_registry_pull.py` against a local Docker engine with host networking for the registry container. Each run pulls a new one-layer image by digest, verifies it and removes its fixture. To repeat the Android install checks, run `python3 scripts/probe_apk_v32.py --serial emulator-5554` with the serial of a disposable API 37 emulator. The script downloads three pinned CTS fixtures and removes the test package between installs.
