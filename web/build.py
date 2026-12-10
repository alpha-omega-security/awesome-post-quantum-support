"""Build a self-contained GitHub Pages site from the root README."""

import json
import re
import shutil
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from html import escape
from pathlib import Path
from string import Template
from tempfile import TemporaryDirectory
from urllib.parse import urljoin

from markdown_it import MarkdownIt
from markdown_it.tree import SyntaxTreeNode

WEB = Path(__file__).resolve().parent
ROOT = WEB.parent
DIST = ROOT / "dist"
CATALOG_SCHEMA_VERSION = 1
REPO = "https://github.com/alpha-omega-security/pq-atlas"
RECORD_COLUMNS = ("Project", "Language / ecosystem", "First supporting release")
REQUIRED_TABLES = {
    "Libraries and runtimes", "Protocol integrations", "Verification tools", "Additional algorithms"
}
SECURITY_COLUMNS = ("Component", "Evidence type", "Version and scope", "Reviewer or issuer", "Date", "Source")
SECURITY_TYPES = {
    "Independent code audit", "Protocol-design review", "Formal verification",
    "Algorithm validation (CAVP)", "Module validation (CMVP)", "Self-review",
}
RELEASE_VERSION = re.compile(
    r"^(?:Since(?: stable)?\s+)?(?:(?:\.NET|Go|JDK)\s+)?v?"
    r"(?P<number>[0-9]+(?:\.[0-9]+)*)(?:p(?P<patch>[0-9]+))?"
    r"(?:-(?P<prerelease>[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?(?=$|[\s;,])"
)


@dataclass(frozen=True)
class ReleaseRecord:
    collection: str
    section: str
    languages: list[str]
    ecosystem: str
    release: str
    release_text: str
    evidence: str


def release_order(text):
    # Only the leading milestone represents the first supporting release.
    match = RELEASE_VERSION.match(text.strip())
    if not match:
        return ()
    numbers = [int(part) for part in match["number"].split(".")]
    while len(numbers) > 1 and numbers[-1] == 0:
        numbers.pop()
    prerelease = match["prerelease"]
    identifiers = tuple(
        (0, int(part)) if part.isdecimal() else (1, part)
        for part in prerelease.split(".")
    ) if prerelease else ()
    return tuple(numbers), not prerelease, int(match["patch"] or 0), identifiers


def render_record(label, record, grouped):
    if grouped:
        identity = (f'<span class="project-name sr">{escape(label)}</span> '
                    f'<strong>{escape(record.collection)}</strong>')
        collection_note = ""
    else:
        identity = f'<strong class="project-name">{escape(label)}</strong>'
        collection_note = f'<p class="record-collection">{escape(record.collection)}</p>'
    return (
        f'<details class="record" data-section="{record.section}" data-languages="{escape("|".join(record.languages))}">'
        f'<summary><span class="record-meta">{identity}'
        f'<span class="ecosystem">{escape(record.ecosystem)}</span></span>'
        f'<span class="release">{record.release}</span>'
        '<span class="toggle" aria-hidden="true"></span></summary>'
        f'<div class="evidence">{collection_note}{record.evidence}</div></details>'
    )


def render_project(label, records):
    if len(records) == 1:
        return render_record(label, records[0], grouped=False)
    ordered = sorted(records, key=lambda record: release_order(record.release_text), reverse=True)
    return (
        f'<details class="project-group"><summary><strong class="project-name">{escape(label)}</strong>'
        f'<span class="record-count">{len(records)} release records</span>'
        '<span class="toggle" aria-hidden="true"></span></summary>'
        f'{"".join(render_record(label, record, grouped=True) for record in ordered)}</details>'
    )


def plain(node):
    if node.type in ("text", "code_inline"):
        return node.content
    if node.type in ("hardbreak", "softbreak"):
        return " "
    return "".join(plain(child) for child in node.children)


def slug(text):
    return re.sub(r"[^\w-]+", "-", text.casefold()).strip("-")


def link_refs(node):
    refs = {}
    for link in node.walk():
        if link.type == "link":
            url = link.attrGet("href")
            refs.setdefault(url, {"label": plain(link), "url": url})
    return list(refs.values())


def check_row(row, lines, width):
    # CommonMark silently pads/truncates ragged rows. Do not publish lost evidence.
    line = row.map[0]
    fields = re.split(r"(?<!\\)\|", lines[line].strip().strip("|"))
    if len(fields) != width or not all(f.strip() for f in fields):
        raise ValueError(f"README.md:{line + 1}: expected {width} nonempty cells")


def security_register(nodes, lines, render):
    """Only explicit (component, release-row source) pairs can annotate a record."""
    scoped = defaultdict(list)
    history = []
    types = set()
    heading = ""
    for node in nodes:
        if node.type == "heading" and node.tag == "h3":
            heading = plain(node)
        if node.type != "table":
            continue
        head, *rest = node.children
        if (heading not in ("Feature-specific evidence", "Project history") or not rest
                or tuple(plain(cell) for cell in head.children[0].children) != SECURITY_COLUMNS):
            raise ValueError("Security evidence: unexpected table heading or columns")
        for row in rest[0].children:
            check_row(row, lines, len(SECURITY_COLUMNS))
            component, kind, scope, issuer, when, source = row.children
            kind = plain(kind)
            where = f"README.md:{row.map[0] + 1}"
            sources = link_refs(source)
            if kind not in SECURITY_TYPES or not any(ref["url"].startswith(("https://", "http://"))
                                                    for ref in sources):
                raise ValueError(f"{where}: security evidence needs a known type and a public source link")
            evidence = {"type": kind, "scope": plain(scope), "reviewer_or_issuer": plain(issuer),
                        "date": plain(when), "sources": sources}
            targets = link_refs(component)
            types.add(kind)
            row.nester_tokens.opening.attrSet("data-security-type", kind)
            if heading == "Feature-specific evidence":
                if len(targets) != 1:
                    raise ValueError(f"{where}: link the component to one release-row source")
                key = (plain(component), targets[0]["url"])
                html = (f'<li data-security-type="{escape(kind)}"><strong>{escape(kind)}</strong>'
                        f' &middot; {render(issuer.children[0])} &middot; {render(when.children[0])}'
                        f'<p>{render(scope.children[0])}</p>{render(source.children[0])}</li>')
                scoped[key].append((html, evidence))
            else:
                history.append({"project": plain(component), "project_links": targets, **evidence})
    return scoped, types, history


def build_catalog(source):
    md = MarkdownIt("commonmark", {"html": False}).enable("table")
    tree = SyntaxTreeNode(md.parse(source))
    lines = source.splitlines()
    for node in tree.walk():
        if node.type == "link":
            href = node.attrGet("href")
            if not href.startswith("#"):
                node.nester_tokens.opening.attrSet("href", urljoin(f"{REPO}/blob/main/", href))

    def render(node):
        return md.renderer.render(node.to_tokens(), md.options, {})

    sections = defaultdict(list)
    section = ""
    for node in tree.children:
        if node.type == "heading" and node.tag == "h2":
            section = plain(node)
        else:
            sections[section].append(node)

    intro = sections.pop("")
    title = plain(next(n for n in intro if n.type == "heading" and n.tag == "h1"))
    notice = ""
    notice_text = None
    description = ""
    reviewed = None
    for node in intro:
        if node.type != "paragraph":
            continue
        text = plain(node)
        if text.startswith("PRE-RELEASE:"):
            notice_text = text
            notice = f'<aside class="notice"><span aria-hidden="true">!</span>{render(node)}</aside>'
        elif text.startswith("Last catalog review:"):
            match = re.match(r"Last catalog review: (\d{4}-\d{2}-\d{2})", text)
            if match:
                reviewed = date.fromisoformat(match[1])
        elif not description:
            description = render(node)
    if not description or not reviewed:
        raise ValueError("README needs an introduction and 'Last catalog review: YYYY-MM-DD'.")

    categories = {}
    projects = defaultdict(list)
    languages = set()
    collections = []
    reference = []
    release_records = []
    scoped, security_types, history = security_register(sections.get("Security evidence", []), lines, render)
    type_options = "".join(f'<option>{escape(t)}</option>' for t in sorted(security_types))
    matches = Counter()
    for name, nodes in sections.items():
        key = slug(name)
        record_count = 0
        prose = []
        for node in nodes:
            if node.type != "table":
                prose.append(render(node))
                continue
            head, *rest = node.children
            headers = [plain(cell) for cell in head.children[0].children]
            if headers[0] != "Project":
                prose.append(render(node))
                continue
            if (tuple(headers[:3]) != RECORD_COLUMNS or headers[-2:] != ["Primary sources", "Checked"]
                    or len(headers) < 6 or len(set(headers)) != len(headers) or not rest):
                raise ValueError(f"{name}: invalid or empty project table")
            for row in rest[0].children:
                line = row.map[0]
                check_row(row, lines, len(headers))
                cells = row.children
                project, ecosystem, release = cells[:3]
                label = plain(project)
                ecosystem_name = plain(ecosystem)
                release_text = plain(release)
                language_list = [s.strip() for s in ecosystem_name.partition("/")[0].split(",")]
                languages.update(language_list)
                checked = date.fromisoformat(plain(cells[-1]))
                sources = link_refs(cells[-2])
                if not sources:
                    raise ValueError(f"README.md:{line + 1}: missing upstream source link")
                entries = []
                for ref in sources:
                    target = (label, ref["url"])
                    if target in scoped:
                        matches[target] += 1
                        entries.extend(scoped[target])
                security = (f'<section class="source-block security"><h4>Security evidence</h4>'
                            f'<ul>{"".join(html for html, _ in entries)}</ul></section>') if entries else ""
                details = []
                detail_text = {}
                for heading, cell in zip(headers[3:-2], cells[3:-2]):
                    value = plain(cell)
                    detail_text[heading] = value
                    # Negative/unknown cells retain their meaning without becoming algorithm hits.
                    index_label = not (value == "—" or value.startswith(("Not established", "See ")))
                    details.append(f'<div><dt data-index="{int(index_label)}">{escape(heading)}</dt>'
                                   f'<dd>{render(cell.children[0])}</dd></div>')
                evidence = (
                    f'<dl>{"".join(details)}</dl>'
                    f'<div class="source-block"><h4>Primary sources</h4>{render(cells[-2].children[0])}</div>'
                    f'{security}'
                    f'<div class="record-foot"><span>Project: {render(project.children[0])}</span>'
                    f'<span>Checked <time>{checked.isoformat()}</time></span></div>'
                )
                release_records.append({
                    "project": label,
                    "project_links": link_refs(project),
                    "collection": key,
                    "languages": language_list,
                    "ecosystem": ecosystem_name,
                    "first_supporting_release": release_text,
                    "details": detail_text,
                    "sources": sources,
                    "checked_on": checked.isoformat(),
                    "security_evidence": [evidence for _, evidence in entries],
                })
                projects[label].append(ReleaseRecord(
                    collection=name, section=key, languages=language_list, ecosystem=ecosystem_name,
                    release=render(release.children[0]), release_text=release_text, evidence=evidence,
                ))
                record_count += 1
        if record_count:
            categories[name] = record_count
            collections.append(f'<section class="collection-note" id="{key}"><h3>{escape(name)}</h3>'
                               f'{"".join(prose)}</section>')
        else:
            if name == "Security evidence":
                prose.insert(0, '<label class="select-box register-filter" hidden>Evidence type '
                             '<select id="register-type"><option value="">All evidence</option>'
                             f'{type_options}</select></label>')
            reference.append(f'<details class="guide" id="{key}"><summary>{escape(name)}'
                             '<span class="toggle" aria-hidden="true"></span></summary>'
                             f'<div class="prose">{"".join(prose)}</div></details>')

    for target in scoped:
        if matches[target] != 1:
            raise ValueError(f"Security evidence for {target[0]}: {target[1]} matches "
                             f"{matches[target]} release records; expected exactly one")
    missing = REQUIRED_TABLES - categories.keys()
    if missing:
        raise ValueError("Missing project table(s): " + ", ".join(sorted(missing)))
    total = sum(categories.values())
    buttons = "".join(f'<button type="button" data-section="{slug(name)}" aria-pressed="false">'
                      f'{escape(name)} <span>{count}</span></button>' for name, count in categories.items())
    options = "".join(f'<option>{escape(lang)}</option>' for lang in sorted(languages, key=str.casefold))
    project_groups = [render_project(label, projects[label]) for label in sorted(projects, key=str.casefold)]
    page = Template((WEB / "index.html").read_text("utf-8")).substitute(
        title=escape(title), repo=REPO, intro=description, notice=notice, total=total,
        projects=len(projects), sections=len(categories), date_iso=reviewed.isoformat(),
        date_label=f"{reviewed:%b} {reviewed.day}, {reviewed.year}", buttons=buttons,
        languages=options, security_options=type_options,
        collections="\n".join(collections), groups="\n".join(project_groups),
        reference="\n".join(reference))
    snapshot = {
        "schema_version": CATALOG_SCHEMA_VERSION,
        "title": title,
        "reviewed_on": reviewed.isoformat(),
        "notice": notice_text,
        "collections": [{"id": slug(name), "name": name, "record_count": count}
                        for name, count in categories.items()],
        "records": release_records,
        "project_security_history": history,
    }
    return page, snapshot


def build_page(source):
    return build_catalog(source)[0]


if __name__ == "__main__":
    page, snapshot = build_catalog((ROOT / "README.md").read_text("utf-8"))
    DIST.mkdir(exist_ok=True)
    (DIST / "index.html").write_text(page, encoding="utf-8")
    shutil.copytree(WEB / "assets", DIST / "assets", dirs_exist_ok=True)
    shutil.copyfile(WEB / "catalog.schema.json", DIST / "catalog.schema.json")
    # A running preview can read the previous snapshot while the new one is written.
    with TemporaryDirectory(dir=DIST) as staging:
        snapshot_file = Path(staging) / "catalog.json"
        snapshot_file.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        snapshot_file.replace(DIST / "catalog.json")
    print(f"Built {DIST / 'index.html'} and {DIST / 'catalog.json'}")
