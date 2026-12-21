"""Where do the tokens and the time of a video go? It reads the transcripts of a session of Claude
Code and of its subagents, and it prints the measures of each agent.

Usage: python tools/video_cost_calls.py <session folder> [<session file>.jsonl]

For each agent: the requests, the tokens (read from the cache, new input, output), the tool calls
by kind, the size of what each kind of call puts into the context, and the time spent waiting for
the commands of the shell.
"""

import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

SHELL_KINDS = [
    ("render", re.compile(r"videogen\s+render|\bm anim\b")),
    ("check", re.compile(r"videogen\s+check")),
    ("sheet", re.compile(r"videogen\s+sheet")),
    ("ffmpeg", re.compile(r"\bffmpeg\b|\bffprobe\b")),
    ("assemble", re.compile(r"videogen\s+(assemble|sync|script|tts|transcript)\b")),
    ("other", re.compile(r".*")),
]


def when(stamp):
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()


def kind_of(command):
    for name, pattern in SHELL_KINDS:
        if pattern.search(command):
            return name
    return "other"


def read_kind(path):
    path = str(path)
    if path.endswith(".png") or path.endswith(".jpg"):
        if "/sheets/" in path or "/tmp/" in path:
            return "image: a frame or a sheet"
        return "image: other"
    if "/references/" in path:
        return "skill: a reference"
    if "SKILL.md" in path:
        return "skill: SKILL.md"
    if "/examples/demo/" in path:
        return "template: a demo scene"
    if "/videogen/" in path:
        return "engine: the source of videogen"
    if "/manim/" in path or "site-packages" in path:
        return "engine: Manim"
    if "/videos/" in path:
        return "project: a file of the video"
    return "other"


def analyze(path, label, role):
    requests = {}
    order = []
    calls = {}            # id of the call: (name, category, start)
    wait = defaultdict(float)
    count = Counter()
    payload = Counter()
    images = Counter()
    first = last = None
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            try:
                row = json.loads(line)
            except Exception:
                continue
            kind = row.get("type")
            stamp = row.get("timestamp")
            if stamp:
                first = first or when(stamp)
                last = when(stamp)
            message = row.get("message") or {}
            content = message.get("content") if isinstance(message, dict) else None
            if kind == "assistant" and isinstance(content, list):
                usage = message.get("usage") or {}
                rid = message.get("id") or row.get("requestRef") or len(order)
                if rid not in requests:
                    requests[rid] = dict(input=0, cache=0, create=0, output=0, think=0, blocks=0)
                    order.append(rid)
                cell = requests[rid]
                cell["input"] = max(cell["input"], usage.get("input_tokens", 0))
                cell["cache"] = max(cell["cache"], usage.get("cache_read_input_tokens", 0))
                cell["create"] = max(cell["create"], usage.get("cache_creation_input_tokens", 0))
                cell["output"] += usage.get("output_tokens", 0) or 0
                cell["think"] += (usage.get("output_tokens_details") or {}).get("thinking_tokens", 0) or 0
                cell["blocks"] += 1
                for block in content:
                    if isinstance(block, dict) and block.get("type") == "tool_use":
                        name = block.get("name") or "?"
                        data = block.get("input") or {}
                        if name == "Bash":
                            category = "shell: " + kind_of(str(data.get("command", "")))
                        elif name == "Read":
                            category = "Read: " + read_kind(data.get("file_path", ""))
                            if str(data.get("file_path", "")).endswith((".png", ".jpg")):
                                images[read_kind(data.get("file_path", ""))] += 1
                        else:
                            category = name
                        calls[block.get("id")] = (category, when(stamp) if stamp else None)
            elif kind == "user" and isinstance(content, list):
                for block in content:
                    if isinstance(block, dict) and block.get("type") == "tool_result":
                        call = calls.pop(block.get("tool_use_id"), None)
                        if call is None:
                            continue
                        category, start = call
                        count[category] += 1
                        size = 0
                        body = block.get("content")
                        if isinstance(body, str):
                            size = len(body)
                        elif isinstance(body, list):
                            for item in body:
                                if isinstance(item, dict) and item.get("type") == "text":
                                    size += len(item.get("text", ""))
                        payload[category] += size
                        if start and stamp:
                            wait[category] += max(0.0, when(stamp) - start)
    n = len(order)
    totals = dict(input=sum(r["input"] for r in requests.values()), cache=sum(r["cache"] for r in requests.values()),
                  create=sum(r["create"] for r in requests.values()), output=sum(r["output"] for r in requests.values()),
                  think=sum(r["think"] for r in requests.values()))
    return dict(label=label, role=role, requests=n, tokens=totals, count=count, payload=payload, wait=wait,
                images=images, minutes=(last - first) / 60 if first and last else 0.0, calls=count)


def main():
    folder = Path(sys.argv[1])
    files = []
    for item in sorted((folder / "subagents").glob("agent-*.jsonl")):
        try:
            meta = json.loads(item.with_name(item.stem + ".meta.json").read_text())
        except Exception:
            meta = {}
        files.append((item, meta.get("description") or item.stem))
    if len(sys.argv) > 2:
        files.append((Path(sys.argv[2]), "MAIN SESSION"))
    rows = []
    for path, label in files:
        rows.append(analyze(path, label, label))

    def short(label):
        return label.replace("Builder of chapter ", "B ").replace("Reviewer of chapter ", "R1 ") \
            .replace("Second reviewer of ", "R2 ")

    print(f"{'agent':7} {'role':14} {'req':>4} {'min':>5} {'cache':>7} {'new':>6} {'out':>6} {'ctx/req':>7} {'shell':>6} {'img':>4}")
    groups = defaultdict(lambda: defaultdict(float))
    for row in rows:
        t = row["tokens"]
        role = short(row["role"])
        ctx = (t["cache"] + t["input"] + t["create"]) / max(1, row["requests"]) / 1000
        imgs = sum(v for k, v in row["images"].items())
        shell = sum(v for k, v in row["count"].items() if k.startswith("shell"))
        print(f"{row['label']:7} {role:14} {row['requests']:4d} {row['minutes']:5.1f} {t['cache']/1e6:7.2f} "
              f"{(t['input']+t['create'])/1e6:6.2f} {t['output']/1e6:6.3f} {ctx:7.1f} {shell:6d} {imgs:4d}")
        band = ("main" if row["label"] == "MAIN SESSION" else "builders" if role.startswith("B ")
                else "reviewers 2" if role.startswith("R2") else "reviewers 1" if role.startswith("R1") else "others")
        g = groups[band]
        g["agents"] += 1
        g["requests"] += row["requests"]
        g["minutes"] += row["minutes"]
        for key in ("cache", "input", "create", "output", "think"):
            g[key] += t[key]
        for category, value in row["count"].items():
            g["n:" + category] += value
            g["p:" + category] += row["payload"][category]
            g["w:" + category] += row["wait"][category]
        for key, value in row["images"].items():
            g["img:" + key] += value
    for band in ("main", "builders", "reviewers 1", "reviewers 2", "others"):
        g = groups.get(band)
        if not g:
            continue
        print(f"\n== {band}: {g['agents']:.0f} agents, {g['requests']:.0f} requests, {g['minutes']:.0f} minutes of agents")
        print(f"   tokens: cache read {g['cache']/1e6:.2f} M, new input {g['input']/1e6 + g['create']/1e6:.2f} M, "
              f"output {g['output']/1e6:.3f} M (thinking {g['think']/1e6:.3f} M); "
              f"context per request {(g['cache']+g['input']+g['create'])/max(1, g['requests'])/1000:.0f} K")
        kinds = sorted(((key[2:], g[key]) for key in g if key.startswith("n:")), key=lambda item: -item[1])
        print("   calls, text put into the context (K tokens, about 4 characters each), and minutes of waiting:")
        for category, number in kinds[:16]:
            print(f"     {category:34} {number:5.0f} calls {g['p:'+category]/4000:8.1f} K {g['w:'+category]/60:7.1f} min")
        for key in g:
            if key.startswith("img:"):
                print(f"     images read: {key[4:]}: {g[key]:.0f}")


if __name__ == "__main__":
    main()
