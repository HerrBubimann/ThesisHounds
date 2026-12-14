"""Check repository-owned Markdown links and section anchors without network access."""

import argparse
import json
import re
import subprocess
import unicodedata
from pathlib import Path
from urllib.parse import unquote, urlsplit

LINK = re.compile(r"!?\[[^\]\n]*\]\((<[^>]+>|[^\s)]+)(?:\s+\"[^\"]*\")?\)")
REFERENCE = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*(<[^>]+>|\S+)", re.M)


def markdown_source(text):
    """Examples and comments are not live document navigation."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    lines, fence = [], None
    for line in text.splitlines():
        marker = re.match(r"^\s{0,3}(`{3,}|~{3,})", line)
        if marker:
            value = marker[1]
            if fence is None:
                fence = value
            elif value[0] == fence[0] and len(value) >= len(fence):
                fence = None
            continue
        if fence is None:
            lines.append(line)
    return "\n".join(lines)


def anchors(text):
    source = markdown_source(text)
    found = set(re.findall(r'<(?:a|h[1-6])\b[^>]*(?:id|name)=["\']([^"\']+)', source))
    counts = {}
    for line in source.splitlines():
        heading = re.match(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$", line)
        if not heading:
            continue
        label = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", heading[1]).lower()
        slug = "".join(c for c in label if unicodedata.category(c)[0] in "LN" or c in " _-")
        slug = slug.replace(" ", "-")
        repeat = counts.get(slug, 0)
        counts[slug] = repeat + 1
        found.add(slug if repeat == 0 else f"{slug}-{repeat}")
    return found


def repository_markdown(root):
    result = subprocess.run(
        [
            "git",
            "-c",
            "core.quotepath=false",
            "ls-files",
            "-z",
            "--cached",
            "--others",
            "--exclude-standard",
            "--",
            "*.md",
        ],
        cwd=root,
        check=True,
        capture_output=True,
    )
    return sorted({root / name.decode("utf-8") for name in result.stdout.split(b"\0") if name})


def check_documents(root, paths):
    root = root.resolve()
    problems, checked, cache = [], 0, {}
    for path in paths:
        relative = path.relative_to(root).as_posix()
        try:
            source = markdown_source(path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError):
            problems.append({"file": relative, "reason": "UNREADABLE_MARKDOWN"})
            continue
        targets = [m[1].strip("<>") for m in LINK.finditer(source)]
        targets.extend(m[1].strip("<>") for m in REFERENCE.finditer(source))
        for value in targets:
            parsed = urlsplit(value)
            if parsed.scheme or parsed.netloc:
                continue
            checked += 1
            target = (
                (
                    (root / unquote(parsed.path).lstrip("/"))
                    if parsed.path.startswith("/")
                    else path.parent / unquote(parsed.path)
                )
                if parsed.path
                else path
            )
            target = target.resolve()
            reason = None
            if not target.is_relative_to(root):
                reason = "LINK_OUTSIDE_REPOSITORY"
            elif not target.exists():
                reason = "MISSING_LOCAL_TARGET"
            elif parsed.fragment and target.suffix.lower() == ".md":
                try:
                    if target not in cache:
                        cache[target] = anchors(target.read_text(encoding="utf-8-sig"))
                    if unquote(parsed.fragment) not in cache[target]:
                        reason = "MISSING_SECTION_ANCHOR"
                except (OSError, UnicodeError):
                    reason = "UNREADABLE_LINK_TARGET"
            if reason:
                problems.append({"file": relative, "target": value, "reason": reason})
    return {"documents": len(paths), "local_links": checked, "problems": problems}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        root = args.root.resolve()
        paths = repository_markdown(root)
        if not paths:
            raise ValueError("EMPTY_MARKDOWN_INVENTORY")
        result = check_documents(root, paths)
    except (OSError, subprocess.SubprocessError, UnicodeError, ValueError):
        print("DOCUMENTATION_CHECK_FAILED: repository inventory unavailable")
        return 1
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"Documentation: {result['documents']} files, {result['local_links']} local links, "
        f"{len(result['problems'])} problems"
    )
    for problem in result["problems"]:
        print(f"{problem['file']}: {problem['reason']}")
    return int(bool(result["problems"]))


if __name__ == "__main__":
    raise SystemExit(main())
