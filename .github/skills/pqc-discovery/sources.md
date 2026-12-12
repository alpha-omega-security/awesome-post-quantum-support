# Discovery sources

Replace `CUTOFF` with the cutoff date (`YYYY-MM-DD`) and `CUTOFF_EPOCH` with
its Unix timestamp. Results are leads only; verify every claim from primary
sources before proposing a row.

## Keywords

Standard names: `ML-KEM`, `ML-DSA`, `SLH-DSA`, `FIPS 203`, `FIPS 204`,
`FIPS 205`, `X25519MLKEM768`, `SecP256r1MLKEM768`, `SecP384r1MLKEM1024`,
`mlkem768x25519-sha256`, `sntrup761x25519`, `X-Wing`, `HQC`, `post-quantum`.

Legacy names (treat as pre-standard unless the source shows final-standard
support): `Kyber`, `Dilithium`, `SPHINCS+`, `X25519Kyber768`.

## GitHub search

Use `--json` and `--limit 50`. For catalog deduplication, skip only results whose
normalized repository URL and feature/milestone are already recorded; do not
exclude entire owners.

```sh
gh search prs "ML-KEM" --merged-at ">CUTOFF" --json repository,title,url,closedAt
gh search prs "ML-DSA" --merged-at ">CUTOFF" --json repository,title,url,closedAt
gh search prs "SLH-DSA" --merged-at ">CUTOFF" --json repository,title,url,closedAt
gh search prs "X25519MLKEM768" --merged-at ">CUTOFF" --json repository,title,url,closedAt
gh search prs "post-quantum" --merged-at ">CUTOFF" --json repository,title,url,closedAt
gh search repos "ML-KEM" --updated ">CUTOFF" --stars ">50" --json fullName,url,description,stargazersCount,license
gh search repos "ML-DSA" --updated ">CUTOFF" --stars ">50" --json fullName,url,description,stargazersCount,license
gh search repos "post-quantum" --updated ">CUTOFF" --stars ">100" --json fullName,url,description,stargazersCount,license
gh search issues "post-quantum" --created ">CUTOFF" --json repository,title,url
```

Merged PRs in popular repositories are the strongest leads. Check for a tagged
release that contains the merge commit before treating the PR as released.

For release notes of a cataloged project:

```sh
gh release view TAG --repo OWNER/REPO --json body,publishedAt,url
```

## License lookup

See the license check in [SKILL.md](SKILL.md#license-check).

```sh
gh api repos/OWNER/REPO/license --jq '.license.spdx_id'
gh api "repos/OWNER/REPO/contents/LICENSE?ref=TAG" --jq '.download_url'
```

GitHub reports `NOASSERTION` (from `gh api`) or `other` (from
`gh search repos`) for both multi-licensed projects and source-available
licenses. For example, BUSL projects report `NOASSERTION`. Read the license
files at the release tag before deciding.

## Catalog release check

```sh
python web/review.py releases
```

This lists new GitHub releases since each project's oldest checked date. Read
the notes for keyword matches. The publisher-index mode in CONTRIBUTING.md
also covers non-GitHub channels.

## Web feeds (`web_fetch`)

- Hacker News stories:
  `https://hn.algolia.com/api/v1/search_by_date?query=ML-KEM&tags=story&numericFilters=created_at_i>CUTOFF_EPOCH`.
  Repeat with `ML-DSA`, `post-quantum` and `PQC`.
- Open Quantum Safe news and releases: `https://openquantumsafe.org/news/`
  and `https://github.com/open-quantum-safe/liboqs/releases`.
- Post-Quantum Cryptography Alliance: `https://pqca.org/blog/`.
- Cloudflare research blog tag: `https://blog.cloudflare.com/tag/post-quantum/`.
- IETF data tracker for new TLS/SSH/LAMPS PQ drafts and RFCs:
  `https://datatracker.ietf.org/doc/search?name=mlkem&activedrafts=on&rfcs=on`.
- Ecosystem notes and Coverage-gaps links in `README.md`. Revisit each linked
  PR or tracking issue.

If the session provides a general web search tool, also search
`"ML-KEM" release`, `"ML-DSA" support added` and `"post-quantum" TLS default`,
restricted to results after the cutoff.
