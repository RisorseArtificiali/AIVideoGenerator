"""What fills the context of the agents, and what it costs to send it again at each request.

Usage: .tools/venv/bin/python tools/video_cost.py <session folder> [<session file>.jsonl]

The session folder is under ~/.claude/projects/<project>/ and holds the subagents/; the session file
is the .jsonl next to it. The reports are printed: per agent, then per group (builders, reviewers).

For each item that enters the context of an agent (the text of a tool result, an image, the
code that the agent writes), its cost is its size times the number of following requests that
send it again. The first request of an agent measures the floor: the system prompt and the brief.
"""

import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from video_cost_calls import kind_of, read_kind   # noqa: E402  (absolute import)

IMAGE = 2000          # tokens of an image read by the tool: an estimate


def when(stamp):
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()


def analyze(path, role):
    n = 0
    seen = set()
    pending = {}
    items = []
    floor = final = 0
    first = last = None
    reads = defaultdict(int)
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            try:
                row = json.loads(line)
            except Exception:
                continue
            stamp = row.get("timestamp")
            if stamp:
                first = first or when(stamp)
                last = when(stamp)
            message = row.get("message") or {}
            content = message.get("content") if isinstance(message, dict) else None
            if row.get("type") == "assistant" and isinstance(content, list):
                rid = message.get("id")
                if rid not in seen:
                    seen.add(rid)
                    final = sum((message.get("usage") or {}).get(k, 0) for k in
                                ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
                    if n == 0:
                        floor = final
                    n += 1
                for block in content:
                    if isinstance(block, dict) and block.get("type") == "tool_use":
                        name = block.get("name") or "?"
                        data = block.get("input") or {}
                        if name in ("Write", "Edit"):
                            items.append((n, "written by the agent: " + name, len(json.dumps(data)) // 4))
                        if name == "Bash":
                            category = "shell result: " + kind_of(str(data.get("command", "")))
                        elif name == "Read":
                            category = "read: " + read_kind(data.get("file_path", ""))
                        else:
                            category = "result of: " + name
                        pending[block.get("id")] = (n, category, name)
            elif row.get("type") == "user" and isinstance(content, list):
                for block in content:
                    if isinstance(block, dict) and block.get("type") == "tool_result":
                        call = pending.pop(block.get("tool_use_id"), None)
                        if call is None:
                            continue
                        k, category, name = call
                        body = block.get("content")
                        size = 0
                        if isinstance(body, str):
                            size = len(body) // 4
                        elif isinstance(body, list):
                            for item in body:
                                if isinstance(item, dict) and item.get("type") == "text":
                                    size += len(item.get("text", "")) // 4
                                elif isinstance(item, dict) and item.get("type") == "image":
                                    size += IMAGE
                        if category.startswith("read: image"):
                            size = IMAGE
                        reads[category] += 1
                        items.append((k, category, size))
    return dict(role=role, n=n, floor=floor, final=final, items=items, reads=reads, minutes=(last - first) / 60)


def band_of(role):
    if role == "MAIN SESSION":
        return "main"
    if role.startswith("Builder"):
        return "builders"
    if role.startswith("Second"):
        return "reviewers 2"
    return "reviewers 1" if role.startswith("Reviewer") else "others"


def main():
    folder = Path(sys.argv[1])
    jobs = []
    for item in sorted((folder / "subagents").glob("agent-*.jsonl")):
        try:
            role = json.loads(item.with_name(item.stem + ".meta.json").read_text()).get("description") or item.stem
        except Exception:
            role = item.stem
        jobs.append((item, role))
    if len(sys.argv) > 2:                       # the file of the main session is optional
        jobs.append((Path(sys.argv[2]), "MAIN SESSION"))
    bands = defaultdict(lambda: defaultdict(float))
    for path, role in jobs:
        row = analyze(path, role)
        g = bands[band_of(role)]
        g["agents"] += 1
        g["requests"] += row["n"]
        g["minutes"] += row["minutes"]
        g["floor"] += row["floor"]
        g["final"] += row["final"]
        for k, category, size in row["items"]:
            g["cost:" + category] += size * max(0, row["n"] - k)
            g["size:" + category] += size
            g["num:" + category] += 1
    for band in ("builders", "reviewers 1", "reviewers 2", "others", "main"):
        g = bands[band]
        agents = g["agents"]
        floor_cost = sum(0 for _ in ())  # the floor is sent at every request: computed per agent below
        print(f"\n== {band}: {agents:.0f} agents, {g['requests']:.0f} requests, {g['minutes']:.0f} minutes")
        if not agents:
            continue
        print(f"   context of the first request (the floor): {g['floor']/agents/1000:.0f} K per agent; "
              f"of the last request: {g['final']/agents/1000:.0f} K per agent")
        total_items = sum(v for k, v in g.items() if k.startswith("cost:"))
        print(f"   tokens sent again because of what entered the context: {total_items/1e6:.1f} M "
              f"(plus the floor and the turn-by-turn overhead of the protocol)")
        rows = sorted(((k[5:], g["cost:" + k[5:]], g["size:" + k[5:]], g.get("num:" + k[5:], 0)) for k in g if k.startswith("cost:")),
                      key=lambda item: -item[1])
        for category, cost, size, number in rows[:14]:
            print(f"     {category:46} {cost/1e6:7.2f} M  ({size/1000:7.0f} K entered, {number/agents:5.1f} per agent)")


main()
