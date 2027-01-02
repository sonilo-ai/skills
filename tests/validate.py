#!/usr/bin/env python3
"""Validate this repo's skills against the tool surfaces they claim to describe.

A skills repo has no build to break, so nothing here has ever failed loudly when
a claim went stale — and claims did go stale: a tool renamed on one server, a
parameter that changes what the default output *contains* shipping undocumented,
a key prefix that was never right. This script is the missing failure.

What it checks:

  1. Frontmatter — `name` matches the directory, required fields present, the
     description within the Agent Skills spec's 1024-char limit.
  2. Tool names — every `tool_name(` mentioned in prose exists on at least one
     server, and anything that exists on only one is labelled as such. This is
     the check that catches `get_sfx_task` being told to hosted-plugin users, who
     have `get_generation_task` instead.
  3. Parameters — every parameter a skill passes exists on that tool, every
     parameter named in a skill's Tool-table signature exists on that tool, and
     every parameter in `must_document` appears somewhere in the repo. The first
     two directions catch invention and a surface left stale behind the prose;
     the third catches silence about a flag that changes cost or output.
  4. Banned tokens — strings that were true once (see tool_surface.json).
  5. Plugin manifests — the Muse Code and Cursor manifests list the same
     skills, at the same version, as the Claude Code one, and point at the
     hosted server.

  6. Self-contained skills — `npx skills add` installs a skill's own directory
     and nothing else, so every file a skill links to has to be inside it. The
     shared guidance is written once in references/ and copied by --sync.

Run: python tests/validate.py            # offline, this is what CI runs
     python tests/validate.py --sync     # copy references/ into the skills that
                                         # link to them, then check
     python tests/validate.py --refresh  # regenerate the local surface from an
                                         # installed sonilo-mcp, then check
Requires PyYAML so the frontmatter is parsed exactly as YAML, not approximated
with a line scanner.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover - exercised by environments, not tests
    print("tests/validate.py needs PyYAML: python -m pip install PyYAML", file=sys.stderr)
    raise SystemExit(2)

ROOT = Path(__file__).resolve().parent.parent
SURFACE = Path(__file__).resolve().parent / "tool_surface.json"
DESCRIPTION_LIMIT = 1024  # Agent Skills spec
# SDK methods the skills mention that are shaped like a tool name.
SDK_METHODS = {"generate_async"}

failures: list[str] = []
notes: list[str] = []


def fail(where: str, message: str) -> None:
    failures.append(f"{where}: {message}")


def note(message: str) -> None:
    notes.append(message)


def parse_frontmatter(text: str, where: str) -> dict:
    """Read and validate the leading YAML frontmatter block."""
    if not text.startswith("---\n"):
        fail(where, "no frontmatter block")
        return {}
    end = text.find("\n---\n", 3)
    if end == -1:
        fail(where, "frontmatter block is never closed")
        return {}
    block = text[4:end]
    try:
        parsed = yaml.safe_load(block) or {}
    except yaml.YAMLError as exc:
        detail = getattr(exc, "problem", None) or str(exc).splitlines()[0]
        mark = getattr(exc, "problem_mark", None)
        location = f" at line {mark.line + 1} column {mark.column + 1}" if mark else ""
        fail(where, f"invalid YAML frontmatter{location}: {detail}")
        return {}
    if not isinstance(parsed, dict):
        fail(where, "frontmatter must be a YAML mapping")
        return {}
    return {str(key): "" if value is None else str(value) for key, value in parsed.items()}


def check_frontmatter(skill_dir: Path, text: str) -> None:
    where = f"{skill_dir.name}/SKILL.md"
    fm = parse_frontmatter(text, where)
    if not fm:
        return
    if fm.get("name") != skill_dir.name:
        fail(where, f"name is {fm.get('name')!r} but the directory is {skill_dir.name!r} — "
                    "the spec ties them together and installed copies resolve by name")
    for field in ("description", "license"):
        if not fm.get(field):
            fail(where, f"missing `{field}`")
    desc = fm.get("description", "")
    if len(desc) > DESCRIPTION_LIMIT:
        fail(where, f"description is {len(desc)} chars, over the spec's {DESCRIPTION_LIMIT}")
    # The description is what routes an agent to the skill. One that never names
    # the product will not be selected when the user says "Sonilo".
    if "sonilo" not in desc.lower():
        fail(where, "description never mentions Sonilo, so it cannot route on the product name")


def markdown_files() -> list[Path]:
    files = sorted(ROOT.glob("*/SKILL.md")) + [ROOT / "README.md", ROOT / "AGENTS.md"]
    files += sorted((ROOT / "references").glob("*.md"))
    return [f for f in files if f.exists()]


def check_tool_names(surface: dict, docs: dict[Path, str]) -> None:
    hosted, local = surface["hosted"], surface["local"]
    known = set(hosted) | set(local)
    hosted_only = set(hosted) - set(local)
    local_only = set(local) - set(hosted)

    for path, text in docs.items():
        rel = path.relative_to(ROOT)
        # A call site looks like `tool_name(` — enough to distinguish a real
        # mention from prose using the same words.
        for name in sorted(set(re.findall(r"\b([a-z][a-z0-9_]{3,})\(", text))):
            if name in known or "_" not in name or name in SDK_METHODS:
                continue
            # Only flag things shaped like our tools, not arbitrary code.
            if re.match(r"^(text|video|audio|get|play|dubbing|generate|list|create|analyze)_", name):
                fail(str(rel), f"mentions `{name}(` which exists on neither server")

    # The divergent-name trap: naming one server's tool without the other's.
    for path, text in docs.items():
        rel = path.relative_to(ROOT)
        for name in sorted(local_only | hosted_only):
            if not re.search(rf"\b{name}\b", text):
                continue
            counterpart = {"get_sfx_task": "get_generation_task",
                           "get_generation_task": "get_sfx_task"}.get(name)
            if counterpart and not re.search(rf"\b{counterpart}\b", text):
                which = "local" if name in local_only else "hosted"
                fail(str(rel), f"names `{name}` (the {which} server's name) without "
                               f"`{counterpart}` — the other half of the users have that one")
        # `proofread` is also an ordinary word and a directory name here, so
        # only a skill that shows the call has to name the hosted tool too.
        if path.name == "SKILL.md" and re.search(r"(?<![\w.])proofread\(", text) \
                and "generate_video_subtitles" not in text:
            fail(str(rel), "calls `proofread(` (the local server's name) without "
                           "`generate_video_subtitles`, its name on the hosted server")


def check_parameters(surface: dict, docs: dict[Path, str]) -> None:
    hosted, local = surface["hosted"], surface["local"]
    all_text = "\n".join(docs.values())

    # Direction 1: a parameter shown being passed must exist on that tool.
    for path, text in docs.items():
        rel = path.relative_to(ROOT)
        for call in re.finditer(r"\b([a-z][a-z0-9_]{3,})\(([^)]{0,400})\)", text):
            tool, args = call.group(1), call.group(2)
            valid = set(hosted.get(tool, [])) | set(local.get(tool, []))
            if not valid and tool not in hosted and tool not in local:
                continue
            for param in re.findall(r"\b([a-z][a-z0-9_]*)\s*=", args):
                if param not in valid:
                    fail(str(rel), f"`{tool}({param}=…)` — {tool} has no `{param}` parameter")

    # Direction 2: the behaviour-changing parameters must be documented in a
    # SKILL.md that covers the tool — not merely somewhere in the repo. An agent
    # loads the skill it was routed to; a note buried in references/ that it
    # never opens does not inform the call it is about to make.
    skills = {p: t for p, t in docs.items() if p.name == "SKILL.md"}
    for tool, params in surface["must_document"].items():
        if tool.startswith("_"):
            continue
        covering = [p for p, t in skills.items() if re.search(rf"\b{tool}\b", t)]
        if not covering:
            fail("coverage", f"no skill mentions `{tool}` at all")
            continue
        for param in params:
            if any(re.search(rf"\b{param}\b", skills[p]) for p in covering):
                continue
            where = ", ".join(sorted(p.parent.name for p in covering))
            elsewhere = " (mentioned only outside the skills)" if re.search(
                rf"\b{param}\b", all_text) else ""
            fail("coverage", f"`{param}` (on {tool}) is missing from the skill(s) that "
                             f"cover it — {where}{elsewhere}; it changes cost or what "
                             "the output contains")


def check_tool_signatures(surface: dict, docs: dict[Path, str]) -> None:
    """Every parameter named in a skill's Tool-table signature must be real.

    Each skill's `## Tool` table states a signature — `dubbing(video_path? |
    video_url?, languages?, ...)` — and it is the densest claim in the file: an
    agent reads it to decide what it may pass. Nothing checked it. The call-site
    check above only fires on a `tool(param=…)` example, so a parameter that
    appears in the signature and in no example was unverified, and the prose can
    move ahead of `tool_surface.json` with no failure anywhere.

    That is exactly what happened to `lipsync`: it shipped, auto-dubbing grew a
    signature entry and a parameter row for it, and the recorded surface was
    never updated — leaving `hosted.dubbing` two releases stale with a green
    build. This check reads the signature as what it is, a claim about the tool.
    """
    hosted, local = surface["hosted"], surface["local"]
    for path, text in docs.items():
        if path.name != "SKILL.md":
            continue
        rel = path.relative_to(ROOT)
        # A table row whose first cell is a whole signature. The `|` separating
        # alternatives is escaped in the markdown, so the cell ends at the
        # backtick, not at the first pipe.
        for row in re.finditer(r"^\|\s*`([a-z][a-z0-9_]*)\(([^`]*)\)`", text, re.M):
            tool, args = row.group(1), row.group(2)
            if tool not in hosted and tool not in local:
                continue  # check_tool_names already reports an unknown tool
            valid = set(hosted.get(tool, [])) | set(local.get(tool, []))
            for param in re.findall(r"[a-z][a-z0-9_]*", args):
                if param not in valid:
                    fail(str(rel), f"`{tool}(…{param}…)` in the Tool table — "
                                   f"{tool} has no `{param}` parameter on either "
                                   "server")


def check_documented_defaults(surface: dict, docs: dict[Path, str]) -> None:
    """A default the docs state must match the schema.

    This is its own check because a wrong default is invisible to every other
    one: the parameter exists, it is documented, the prose reads fine — and the
    agent still calls the tool expecting the opposite behaviour. `ducking` was
    documented as defaulting on for a release after the API flipped it off.

    Only parameter tables are inspected: a row shaped
    `| \\`name\\` | type | default | notes |`.
    """
    defaults: dict[str, str] = surface.get("defaults", {})
    if not defaults:
        return
    for path, text in docs.items():
        if path.name != "SKILL.md":
            continue
        rel = path.relative_to(ROOT)
        for row in re.finditer(r"^\|\s*`([a-z_]+)`\s*\|([^|]*)\|([^|]*)\|", text, re.M):
            param, stated = row.group(1), row.group(3).strip()
            want = defaults.get(param)
            if want is None:
                continue
            # The stated cell may carry qualifiers ("`false` for x, ON for y").
            # Only a cell that names the opposite boolean and never the right
            # one is wrong; anything ambiguous is left to a human.
            opposite = {"false": "true", "true": "false"}.get(want)
            if not opposite:
                continue
            has_right = re.search(rf"\b{want}\b", stated, re.I)
            has_wrong = re.search(rf"\b{opposite}\b|\bON\b", stated) if want == "false" \
                else re.search(rf"\b{opposite}\b|\boff\b", stated, re.I)
            if has_wrong and not has_right:
                fail(str(rel), f"documents `{param}` as defaulting to {stated!r}, but the "
                               f"tool schema says {want!r}")


def check_cli_claims(surface: dict, docs: dict[Path, str]) -> None:
    """A "no CLI command" claim must be true, and a shown command must exist.

    This check exists because six lines saying `video_to_video_music` and
    `video_to_video_sfx` had no CLI command outlived the release that added
    both, then survived a full repo restructure by moving to new files. The
    claim reads as a fact and sends people to write SDK code instead of running
    one command, and nothing here could see it: the manifest knew the tools but
    not the CLI.
    """
    cli = surface.get("cli")
    if not cli:
        return
    commands = set(cli["commands"])
    genuinely_absent = {k for k in cli["no_command"] if not k.startswith("_")}
    tool_to_command = cli["tool_to_command"]
    flag_surface = cli.get("flags", {})

    for path, text in docs.items():
        rel = path.relative_to(ROOT)

        # 1. "no CLI command for X" is only allowed when X really has none.
        for m in re.finditer(
            r"no CLI command[^.]{0,80}?`(\w+)`|`(\w+)`[^.]{0,60}?has \*\*no CLI command", text
        ):
            tool = m.group(1) or m.group(2)
            if tool in genuinely_absent:
                continue
            if tool in tool_to_command:
                fail(str(rel), f"claims `{tool}` has no CLI command, but "
                               f"`sonilo {tool_to_command[tool]}` exists")

        # 1b. A skill that declares the CLI as a transport must have one. The
        #     frontmatter promise and the tool-to-command map have to agree, or
        #     an agent follows the routing block into a command that does not
        #     exist for this tool.
        if path.name == "SKILL.md" and "sonilo whoami" in text:
            shows_a_command = re.search(
                r"(?:^|\$ |`|>\s)\s*sonilo (?!whoami|login|logout)[a-z][a-z-]{2,}",
                text, re.M)
            if not shows_a_command:
                absent = sorted(t for t in genuinely_absent if re.search(rf"\b{t}\b", text))
                because = f" — {', '.join(absent)} has no CLI command" if absent else ""
                fail(str(rel), "routes to the CLI but shows no `sonilo` command to "
                               f"run{because}")

        # 2. Any `sonilo <subcommand>` shown must be a real subcommand. Only
        #    shell invocations count: `from sonilo import Sonilo` is Python, and
        #    matching it would report `import` as a missing subcommand in every
        #    skill that shows the SDK.
        for line in text.splitlines():
            if "import" in line:
                continue
            # Leading `> `, indentation and list markers are all normal in
            # these files; a command inside a blockquote is still a command.
            m = re.search(r"(?:^|\$ |`|>\s|^\s*[-*]\s)\s*sonilo ([a-z][a-z-]{2,})\b",
                          line.lstrip("> ").rstrip() if line.lstrip().startswith(">") else line)
            if not m:
                continue
            sub = m.group(1)
            if sub not in commands:
                fail(str(rel), f"shows `sonilo {sub}`, which is not a CLI subcommand")
                continue

            # 3. And the options passed to it must exist. A subcommand that is
            #    real with a flag that is not reads exactly as authoritative,
            #    and `--async` on `sonilo dubbing` got written here that way:
            #    the command has always been async, so the flag never existed.
            known = set(flag_surface.get("global", []))
            known |= set(flag_surface.get("per_command", {}).get(sub, []))
            if not known:
                continue
            for flag in re.findall(r"(?<![\w-])(--[a-z][a-z-]+)", line[m.end():]):
                if flag not in known:
                    fail(str(rel), f"shows `sonilo {sub} {flag}`, which is not one "
                                   f"of its options")


def check_banned_tokens(surface: dict, docs: dict[Path, str]) -> None:
    for path, text in docs.items():
        rel = path.relative_to(ROOT)
        for token, instead in surface["banned_tokens"].items():
            if token.startswith("_"):
                continue
            if token in text:
                fail(str(rel), f"contains {token!r} — {instead}")


def check_key_prefix(docs: dict[Path, str]) -> None:
    """Keys are `sk-` + hex. `sk_...` reads as correct and is not."""
    for path, text in docs.items():
        rel = path.relative_to(ROOT)
        for m in re.finditer(r"\bsk[_s]+[a-z0-9]*\.{0,3}", text):
            if not m.group(0).startswith("sk-"):
                fail(str(rel), f"shows {m.group(0)!r}; minted keys look like `sk-…`")


HOSTED_MCP_URL = "https://api.sonilo.com/mcp"


def check_plugin_manifests() -> None:
    """Three manifests list the skills; a skill added to one and not the others
    ships to a host silently missing."""
    claude = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())
    muse = json.loads((ROOT / ".muse-plugin" / "plugin.json").read_text())
    where = ".muse-plugin/plugin.json"
    expected = {p.removeprefix("./") for p in claude["skills"]}
    on_disk = {p.parent.name for p in ROOT.glob("*/SKILL.md")}
    if expected != on_disk:
        fail(".claude-plugin/plugin.json",
             f"skills {sorted(expected ^ on_disk)} are in the manifest or on disk, not both")
    listed = muse.get("capabilities", {}).get("skills", [])
    ids = {s["id"] for s in listed}
    if ids != expected:
        fail(where, f"skills differ from .claude-plugin/plugin.json: {sorted(ids ^ expected)}")
    for s in listed:
        if s["path"] != f"{s['id']}/SKILL.md":
            fail(where, f"skill {s['id']!r} points at {s['path']!r}")
    if muse.get("version") != claude.get("version"):
        fail(where, f"version {muse.get('version')} but .claude-plugin/plugin.json is "
                    f"{claude.get('version')} — bump all three")
    urls = [m.get("url") for m in muse.get("capabilities", {}).get("mcpServers", [])]
    if urls != [HOSTED_MCP_URL]:
        fail(where, f"mcpServers should be exactly the hosted server {HOSTED_MCP_URL}, got {urls}")

    cursor = json.loads((ROOT / ".cursor-plugin" / "plugin.json").read_text())
    where = ".cursor-plugin/plugin.json"
    paths = cursor.get("skills", [])
    if sorted(paths) != sorted(f"./{name}/SKILL.md" for name in expected):
        fail(where, f"skills should be ./<name>/SKILL.md for exactly the skills in "
                    f".claude-plugin/plugin.json, got {paths}")
    if cursor.get("version") != claude.get("version"):
        fail(where, f"version {cursor.get('version')} but .claude-plugin/plugin.json is "
                    f"{claude.get('version')} — bump all three")
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?", cursor.get("name", "")):
        fail(where, f"name {cursor.get('name')!r} must be lowercase kebab-case")
    if not (ROOT / cursor.get("logo", "")).is_file():
        fail(where, f"logo {cursor.get('logo')!r} is not a file in the repo")
    servers = cursor.get("mcpServers", {})
    if [srv.get("url") for srv in servers.values()] != [HOSTED_MCP_URL]:
        fail(where, f"mcpServers should be exactly the hosted server {HOSTED_MCP_URL}, got {servers}")


RELATIVE_LINK = re.compile(r"\]\((?!https?://|#|mailto:)([^)\s#]+)(?:#[^)]*)?\)")


def wanted_references(skill_dir: Path) -> set[str]:
    """Names of the shared files a skill needs: those its SKILL.md links to in
    its own references/, and those these link to in turn."""
    found: set[str] = set()
    queue = re.findall(r"\]\((?:\./)?references/([\w-]+\.md)", (skill_dir / "SKILL.md").read_text())
    while queue:
        name = queue.pop()
        if name in found:
            continue
        found.add(name)
        source = ROOT / "references" / name
        if source.exists():
            queue += re.findall(r"\]\(\./([\w-]+\.md)", source.read_text())
    return found


def sync_references() -> None:
    """Write each skill's copies of the shared files it links to."""
    for skill in sorted(ROOT.glob("*/SKILL.md")):
        folder, want = skill.parent / "references", wanted_references(skill.parent)
        for name in sorted(want):
            source = ROOT / "references" / name
            if not source.exists():
                continue  # check_self_contained reports it
            folder.mkdir(exist_ok=True)
            (folder / name).write_bytes(source.read_bytes())
        for extra in folder.glob("*.md") if folder.exists() else []:
            # Only our own leftovers: a file that exists nowhere else is kept.
            if extra.name not in want and (ROOT / "references" / extra.name).exists():
                extra.unlink()


def check_self_contained() -> None:
    """A link out of the skill's directory is dead once the skill is installed.

    Eleven skills shipped `../references/...` links until 2.7.1: they
    worked in this repo and in the Claude Code plugin, which carry the whole
    tree, and nowhere that `npx skills add` had been run. Links to a sibling
    skill (`../account`) are allowed: they name another skill to load.
    """
    skills = {p.parent.name for p in ROOT.glob("*/SKILL.md")}
    for skill in sorted(ROOT.glob("*/SKILL.md")):
        base, want = skill.parent, wanted_references(skill.parent)
        for path in [skill, *sorted((base / "references").glob("*.md"))]:
            rel = str(path.relative_to(ROOT))
            for link in RELATIVE_LINK.findall(path.read_text()):
                if re.fullmatch(r"\.\./[\w-]+/?", link) and link.strip("./") in skills and path == skill:
                    continue
                target = (path.parent / link).resolve()
                if not target.is_relative_to(base.resolve()):
                    fail(rel, f"links to {link!r}, outside the skill's directory — it is not there "
                              "once the skill is installed. Link to references/<file>.md and run "
                              "`python tests/validate.py --sync`")
                elif not target.exists():
                    fail(rel, f"links to {link!r}, which does not exist — run "
                              "`python tests/validate.py --sync`")
        for name in sorted(want):
            source, copy = ROOT / "references" / name, base / "references" / name
            if source.exists() and copy.exists() and source.read_bytes() != copy.read_bytes():
                fail(str(copy.relative_to(ROOT)), f"differs from references/{name} — edit that one, then run "
                                                  "`python tests/validate.py --sync`")
        for copy in sorted((base / "references").glob("*.md")):
            if copy.name not in want:
                fail(str(copy.relative_to(ROOT)), "nothing in this skill links to it")


def refresh_local_surface(surface: dict) -> None:
    """Regenerate the `local` block by introspecting an installed sonilo-mcp."""
    import asyncio
    import logging

    logging.disable(logging.WARNING)
    try:
        from sonilo_mcp.api import mcp  # type: ignore
    except ImportError:
        print("--refresh needs sonilo-mcp installed: pip install sonilo-mcp", file=sys.stderr)
        raise SystemExit(2)
    tools = asyncio.run(mcp.list_tools())
    fresh = {t.name: list((t.inputSchema or {}).get("properties", {}).keys()) for t in tools}
    if fresh != surface["local"]:
        added = set(fresh) - set(surface["local"])
        removed = set(surface["local"]) - set(fresh)
        note(f"local surface refreshed: +{sorted(added) or '[]'} -{sorted(removed) or '[]'}")
        surface["local"] = fresh
        SURFACE.write_text(json.dumps(surface, indent=2) + "\n")
    else:
        note("local surface already matches the installed sonilo-mcp")


def main() -> int:
    surface = json.loads(SURFACE.read_text())
    if "--refresh" in sys.argv:
        refresh_local_surface(surface)
    if "--sync" in sys.argv:
        sync_references()

    docs = {p: p.read_text() for p in markdown_files()}
    for skill in sorted(ROOT.glob("*/SKILL.md")):
        check_frontmatter(skill.parent, docs[skill])
    check_tool_names(surface, docs)
    check_parameters(surface, docs)
    check_tool_signatures(surface, docs)
    check_documented_defaults(surface, docs)
    check_cli_claims(surface, docs)
    check_banned_tokens(surface, docs)
    check_key_prefix(docs)
    check_plugin_manifests()
    check_self_contained()

    for line in notes:
        print(f"note: {line}")
    print(f"checked {len(docs)} files, {len(list(ROOT.glob('*/SKILL.md')))} skills, "
          f"{len(surface['hosted'])} hosted tools, {len(surface['local'])} local tools")
    if failures:
        print(f"\n{len(failures)} problem(s):\n", file=sys.stderr)
        for line in failures:
            print(f"  - {line}", file=sys.stderr)
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
