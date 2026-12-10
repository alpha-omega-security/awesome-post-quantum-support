import unittest

from build import build_catalog, build_page


def catalog(row):
    intro = """# Fixture catalog

**PRE-RELEASE: Verify upstream.**

A guide to the test ecosystem.

**Last catalog review: 2025-10-09.**
"""
    table = """
| Project | Language / ecosystem | First supporting release | Coverage | Primary sources | Checked |
| --- | --- | --- | --- | --- | --- |
"""
    sections = ("Libraries and runtimes", "Protocol integrations", "Verification tools", "Additional algorithms")
    return intro + "".join(f"\n## {name}\n{table}{row}\n" for name in sections)


ROW = r"| [Fixture](https://example.org/) | C#, F# / SDK | **Unknown** | `A\|B` only | [Notes](notes.md) | 2025-09-08 |"


class SiteBuildTests(unittest.TestCase):
    def test_repository_and_relative_source_links_use_renamed_repository(self):
        page, snapshot = build_catalog(catalog(ROW))
        repo = "https://github.com/alpha-omega-security/pq-atlas"
        self.assertIn(f'href="{repo}"', page)
        self.assertIn(f'href="{repo}/blob/main/CONTRIBUTING.md"', page)
        self.assertIn(f'href="{repo}/blob/main/notes.md"', page)
        self.assertIn({"label": "Notes", "url": f"{repo}/blob/main/notes.md"},
                      snapshot["records"][0]["sources"])

    def test_links_to_catalog_json_in_head_and_main_navigation(self):
        page = build_page(catalog(ROW))
        head = page.split("</head>", 1)[0]
        navigation = page.split('<nav aria-label="Main navigation">', 1)[1].split("</nav>", 1)[0]
        self.assertIn('<link rel="alternate" type="application/json" href="./catalog.json" title="Catalog JSON">', head)
        self.assertIn('<a href="./catalog.json">Catalog JSON</a>', navigation)

    def test_reads_records_and_notice_without_treating_templates_as_data(self):
        source = catalog(ROW) + "\n## Contributing\n\n```markdown\n" + ROW + "\n```\n"
        result = build_page(source)
        self.assertEqual(result.count('class="record"'), 4)
        self.assertIn("<b>1</b><span>Projects &amp; packages", result)
        self.assertIn('datetime="2025-10-09"', result)
        self.assertIn("PRE-RELEASE: Verify upstream.", result)
        self.assertIn("<code>A|B</code> only", result)
        self.assertIn('<span class="release"><strong>Unknown</strong>', result)
        self.assertIn('<option>F#</option>', result)
        self.assertIn("/blob/main/notes.md", result)
        self.assertEqual(build_page(source.replace("Verify upstream.", "Changed notice.")).count("Changed notice."), 1)

    def test_does_not_silently_publish_a_truncated_or_unverifiable_row(self):
        for broken in (ROW.replace(r"A\|B", "A|B"), ROW.replace("[Notes](notes.md)", "uncited")):
            with self.subTest(broken=broken), self.assertRaisesRegex(ValueError, r"README\.md:\d+"):
                build_page(catalog(broken))

    def test_groups_same_name_across_and_within_collections(self):
        other = ROW.replace("[Fixture]", "[Other project]")
        source = catalog(ROW).replace(ROW, f"{ROW}\n{other}\n{ROW}", 1)
        result = build_page(source)
        self.assertEqual(result.count('class="project-group"'), 1)
        group_start = '<details class="project-group"><summary><strong class="project-name">Fixture</strong>'
        fixture, single = result.split(group_start, 1)[1].rsplit('<details class="record"', 1)
        self.assertEqual(fixture.count('class="record"'), 5)
        self.assertTrue(fixture.rstrip().endswith("</details></details>"))
        self.assertIn('<span class="record-count">5 release records</span>', fixture)
        self.assertEqual(fixture.count('data-section="libraries-and-runtimes"'), 2)
        self.assertIn('data-section="protocol-integrations"', fixture)
        self.assertIn('<strong class="project-name">Other project</strong>', single)
        self.assertIn('<span class="release"><strong>Unknown</strong>', single)
        self.assertIn('class="collection-note" id="protocol-integrations"', result)

    def test_sorts_project_records_by_first_supporting_version_descending(self):
        versions = (
            "**Unknown** earliest release; documented in **99.0.0**.",
            "**3.8.9** first feature; **40.0.0** later feature.",
            "**3.8.10-rc.2** early candidate.",
            "**3.8.10p2** portable patch.",
            "Since **3.8.10** stable.",
            "**3.8.10-rc.10** later candidate.",
            "3.8.9.0 equivalent version.",
            "**`snapshot-2025-10`** development snapshot.",
        )
        rows = "\n".join(ROW.replace("**Unknown**", version) for version in versions)
        result = build_page(catalog(ROW).replace(ROW, rows, 1))
        labels = (
            "portable patch",
            "stable.",
            "later candidate",
            "early candidate",
            "first feature",
            "equivalent version",
            "earliest release",
            "development snapshot",
        )
        positions = [result.index(label, result.index('<div id="project-list">')) for label in labels]
        self.assertEqual(positions, sorted(positions))

    def test_missing_table_is_reported_instead_of_dropping_a_collection(self):
        with self.assertRaisesRegex(ValueError, "Missing project table.*Protocol integrations"):
            build_page(catalog(ROW).replace("## Protocol integrations", "## Renamed section"))

    def test_exports_the_same_release_records_as_the_page(self):
        page, snapshot = build_catalog(catalog(ROW))
        self.assertEqual(snapshot["schema_version"], 1)
        self.assertEqual(snapshot["reviewed_on"], "2025-10-09")
        self.assertEqual(snapshot["notice"], "PRE-RELEASE: Verify upstream.")
        self.assertEqual(len(snapshot["records"]), page.count('class="record"'))
        self.assertEqual([row["collection"] for row in snapshot["records"]],
                         [column["id"] for column in snapshot["collections"]])
        record = snapshot["records"][0]
        self.assertEqual(record["project"], "Fixture")
        self.assertEqual(record["languages"], ["C#", "F#"])
        self.assertEqual(record["first_supporting_release"], "Unknown")
        self.assertEqual(record["details"], {"Coverage": "A|B only"})
        self.assertEqual(record["checked_on"], "2025-09-08")
        self.assertEqual(record["sources"][0]["label"], "Notes")
        self.assertTrue(record["sources"][0]["url"].endswith("/blob/main/notes.md"))

    def test_scoped_evidence_is_not_a_project_wide_or_inherited_badge(self):
        source = catalog(ROW).replace("[Notes](notes.md)", "[Release](handshake.md)", 1)
        source += SECURITY
        result, snapshot = build_catalog(source)
        records, register = result.split('<details class="guide" id="security-evidence">')
        self.assertEqual(records.count('class="record"'), 4)
        self.assertEqual(records.count("Tunnel handshake only"), 1)
        self.assertNotIn("Older parser only", records)
        self.assertIn("Older parser only", register)
        self.assertIn("Tunnel handshake only", register)
        self.assertIn("<option>Protocol-design review</option>", records)
        self.assertNotIn('data-section="security-evidence"', result)
        scoped = [entry for row in snapshot["records"] for entry in row["security_evidence"]]
        self.assertEqual([entry["scope"] for entry in scoped], ["Tunnel handshake only"])
        self.assertEqual(scoped[0]["sources"], [{"label": "Statement", "url": "https://example.org/review"}])
        self.assertEqual(snapshot["project_security_history"][0]["scope"], "Older parser only")

    def test_rejects_missing_and_ambiguous_evidence_targets(self):
        for target, count in (("handshake.md", 0), ("notes.md", 4)):
            with self.subTest(target=target), self.assertRaisesRegex(ValueError, f"matches {count} release records"):
                build_page(catalog(ROW) + SECURITY.replace("handshake.md", target))

    def test_rejects_unsupported_or_unsourced_evidence(self):
        for bad in (SECURITY.replace("Independent code audit", "Gold"),
                    SECURITY.replace("[Report](https://example.org/audit)", "Not provided")):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "type and a public source"):
                build_page(catalog(ROW) + bad)


SECURITY_HEADER = """
| Component | Evidence type | Version and scope | Reviewer or issuer | Date | Source |
| --- | --- | --- | --- | --- | --- |
"""
SECURITY = f"""
## Security evidence

### Feature-specific evidence
{SECURITY_HEADER}| [Fixture](handshake.md) | Protocol-design review | Tunnel handshake only | A reviewer | 2025 | [Statement](https://example.org/review) |

### Project history
{SECURITY_HEADER}| [Fixture](https://example.org/) | Independent code audit | Older parser only | An auditor | 2019 | [Report](https://example.org/audit) |
"""
