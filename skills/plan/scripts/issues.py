#!/usr/bin/env python3
"""計画 (plan.json) のとおりに、GitHub の Issue・親子・待つ順・Project をそろえる。

  python3 issues.py check  plan.json   手元だけで、循環・書き間違い・一番長い列を確かめる
  python3 issues.py pull   plan.json   すでにある Issue (number を書いたもの) の題名と本文を手元に写す
  python3 issues.py apply  plan.json   足りないものを作り、違うものを直す。途中で止まっても、もう一度実行すれば続きから進む
  python3 issues.py verify plan.json   GitHub を読み、計画と違う所を出す (何も変えない)

plan.json の形は SKILL.md にある。作った番号と、最後に書いた中身は、隣の state.json に残す。
"""

import hashlib
import json
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LONG_BODY = 1500
PLACEHOLDER = re.compile(r"#\{([\w-]+)\}")


class Stop(Exception):
    pass


def gh(args, data=None, create=False):
    """gh api を呼ぶ。create のときは、二重に作らないよう、回数の制限で断られたときだけやり直す。"""
    out = ""
    for wait in (3, 10, 30, 0):
        done = subprocess.run(
            ["gh", "api", *args, *(["--input", "-"] if data is not None else [])],
            input=None if data is None else json.dumps(data),
            capture_output=True,
            text=True,
        )
        if done.returncode == 0:
            return json.loads(done.stdout) if done.stdout.strip() else None
        out = (done.stderr + done.stdout).strip()
        limited = "too many" in out.lower() or "rate limit" in out.lower()
        broken = any(word in out for word in ("EOF", "TLS", "timeout", "HTTP 502", "HTTP 503"))
        if not wait or not (limited or (broken and not create)):
            break
        time.sleep(wait)
    raise Stop(f"gh api {' '.join(args)[:200]}\n{out[:400]}")


def graphql(query, **variables):
    return gh(["graphql"], {"query": query, "variables": variables})["data"]


FIELDS = """id databaseId number title body state repository{nameWithOwner} parent{number repository{nameWithOwner}}
  blockedBy(first:100){nodes{databaseId number repository{nameWithOwner}}}"""


def name(issue):
    return f"{issue['repository']['nameWithOwner']}#{issue['number']}"


def read(refs):
    """owner/repo#番号 の Issue を、15 件ずつまとめて読む。"""

    def part(some):
        query = []
        for index, ref in enumerate(some):
            owner, repo, number = re.split(r"[/#]", ref)
            query.append(f'i{index}:repository(owner:"{owner}",name:"{repo}"){{issue(number:{number}){{{FIELDS}}}}}')
        data = graphql("{" + " ".join(query) + "}")
        return [data[f"i{index}"]["issue"] for index in range(len(some))]

    refs = list(refs)
    parts = parallel(part, [refs[i : i + 15] for i in range(0, len(refs), 15)])
    return dict(zip(refs, [issue for some in parts for issue in some]))


def parallel(work, items):
    with ThreadPoolExecutor(3) as pool:
        return list(pool.map(work, items))


def digest(title, body):
    return hashlib.sha256(f"{title}\n{body}".encode()).hexdigest()[:16]


def clean(text):
    return (text or "").replace("\r", "").strip()


class Plan:
    def __init__(self, path):
        self.dir = Path(path).resolve().parent
        self.data = json.loads(Path(path).read_text())
        self.repo = self.data["repo"]
        self.root = self.data["root"]
        self.issues = {i["key"]: i for i in self.data["issues"]}
        self.state_path = self.dir / "state.json"
        self.state = json.loads(self.state_path.read_text()) if self.state_path.exists() else {}
        for key, issue in self.issues.items():
            if "number" in issue:
                self.state.setdefault(key, {"number": issue["number"]})

    def save(self):
        self.state_path.write_text(json.dumps(self.state, ensure_ascii=False, indent=1))

    def repo_of(self, key):
        return self.issues[key].get("repo", self.repo)

    def path(self, key):
        return f"repos/{self.repo_of(key)}/issues/{self.state[key]['number']}"

    def ref(self, key):
        """ほかの Issue・計画の外の Issue を owner/repo#番号 にする。"""
        if key in self.issues:
            return f"{self.repo_of(key)}#{self.state[key]['number']}"
        return self.repo + key if key.startswith("#") else key

    def above(self, key):
        parent = self.issues[key].get("parent")
        return self.ref(parent) if parent else f"{self.repo}#{self.root}"

    def body(self, key):
        home = self.repo_of(key)

        def number(match):
            ref = self.ref(match[1])
            return ref.removeprefix(home) if ref.startswith(home + "#") else ref

        return clean(PLACEHOLDER.sub(number, self.raw_body(key)))

    def raw_body(self, key):
        return (self.dir / self.issues[key]["body_file"]).read_text()

    def waits(self, key):
        return self.issues[key].get("blocked_by", [])

    def children(self, key):
        return [k for k, i in self.issues.items() if i.get("parent") == key]


def check(plan):
    errors, warnings = [], []
    if len(plan.issues) != len(plan.data["issues"]):
        errors.append("同じ key が 2 つある")
    for key, issue in plan.issues.items():
        parent = issue.get("parent")
        if parent and parent not in plan.issues:
            errors.append(f"{key}: 親 {parent} が計画に無い")
        for wait in plan.waits(key):
            if wait not in plan.issues and not re.fullmatch(r"([\w.-]+/[\w.-]+)?#\d+", wait):
                errors.append(f"{key}: 待つ相手 {wait} が計画に無い")
            if wait == parent or issue.get("parent") and wait in plan.children(key):
                errors.append(f"{key}: 親か子を待っている")
        if not (plan.dir / issue["body_file"]).exists():
            errors.append(f"{key}: 本文 {issue['body_file']} が無い")
            continue
        text = plan.raw_body(key)
        errors += [f"{key}: 本文の #{{{k}}} が計画に無い" for k in PLACEHOLDER.findall(text) if k not in plan.issues]
        if len(text) > LONG_BODY:
            warnings.append(f"{key}: 本文が {len(text)} 字 (目安は {LONG_BODY} 字まで)")
    if errors:
        raise Stop("\n".join(errors))

    longest = {}

    def chain(key, seen=()):
        if key in seen:
            raise Stop("待つ順が輪になっている: " + " → ".join([*seen[seen.index(key):], key]))
        if key not in longest:
            before = [chain(w, (*seen, key)) for w in plan.waits(key) if w in plan.issues]
            longest[key] = max(before, key=len, default=[]) + [key]
        return longest[key]

    for key in plan.issues:
        chain(key)
    leaves = [k for k in plan.issues if not plan.children(k)]
    print(f"Issue {len(plan.issues)} 件 (子の無いもの {len(leaves)} 件)")

    def show(key):
        return key + "🙋" * ("needs-human" in plan.issues[key].get("labels", []))

    print("一番長い列:", " → ".join(map(show, max(longest.values(), key=len))))
    for key in [k for k in plan.issues if plan.children(k)] or [None]:
        start = [k for k in (plan.children(key) if key else leaves) if not plan.waits(k)]
        print(f"すぐ始められる ({key or '全体'}):", "、".join(map(show, start)) or "なし")
    print("計画の外を待つ:", "、".join(f"{k} ← {w}" for k in plan.issues for w in plan.waits(k) if w not in plan.issues) or "なし")
    for warning in warnings:
        print("⚠️", warning)


def pull(plan):
    for key in plan.issues:
        if key in plan.state and "digest" not in plan.state[key]:
            now = gh([plan.path(key)])
            (plan.dir / plan.issues[key]["body_file"]).write_text(clean(now["body"]) + "\n")
            plan.state[key].update(id=now["id"], node=now["node_id"], digest=digest(now["title"], clean(now["body"])))
            print(f"{key}: {plan.ref(key)} の本文を写した。題名: {now['title']}")
    plan.save()


def apply(plan):
    check(plan)
    known = [k for k in plan.issues if k in plan.state]
    unread = [plan.ref(k) for k in known if "digest" not in plan.state[k]]
    if unread:
        raise Stop("先に pull で、今の本文を写す: " + "、".join(unread))
    now = read(plan.ref(k) for k in known)
    changed = []
    for key in known:
        live = digest(now[plan.ref(key)]["title"], clean(now[plan.ref(key)]["body"]))
        if live != plan.state[key]["digest"]:
            changed.append(plan.ref(key))
    if changed:
        raise Stop("前に書いたあと、GitHub で題名か本文が変わっている。取り込むか確かめてから、state.json の digest を消して pull する: " + "、".join(changed))

    # 番号を先に取る。本文には、ほかの Issue の番号が入るため
    for key, issue in plan.issues.items():
        if key not in plan.state:
            text = "(本文を準備しています)"
            made = gh([f"repos/{plan.repo_of(key)}/issues", "-X", "POST"], {"title": issue["title"], "body": text, "labels": issue.get("labels", [])}, create=True)
            plan.state[key] = {"number": made["number"], "id": made["id"], "node": made["node_id"], "digest": digest(made["title"], text), "new": True}
            plan.save()
            print(f"作った: {plan.ref(key)} {issue['title']}")

    def write(key):
        title, body = plan.issues[key]["title"], plan.body(key)
        if digest(title, body) != plan.state[key]["digest"]:
            gh([plan.path(key), "-X", "PATCH"], {"title": title, "body": body})
            plan.state[key]["digest"] = digest(title, body)

    try:
        parallel(write, plan.issues)
    finally:
        plan.save()

    outside = {w for k in plan.issues for w in plan.waits(k) if w not in plan.issues}
    now = read({plan.ref(k) for k in [*plan.issues, *outside]})
    # 親子は、計画の順に並ぶように 1 件ずつ足す
    for key in plan.issues:
        above = now[plan.ref(key)]["parent"]
        if not above or name(above) != plan.above(key):
            repo, number = plan.above(key).split("#")
            gh([f"repos/{repo}/issues/{number}/sub_issues", "-X", "POST"], {"sub_issue_id": plan.state[key]["id"], "replace_parent": True})

    def order(key):
        path = f"{plan.path(key)}/dependencies/blocked_by"
        have = {name(i): i["databaseId"] for i in now[plan.ref(key)]["blockedBy"]["nodes"]}
        want = {plan.ref(w) for w in plan.waits(key)}
        for ref in sorted(want - set(have)):
            gh([path, "-X", "POST"], {"issue_id": now[ref]["databaseId"]})
        # 外すのは、このスクリプトが前に足したものだけ。人が足したものは残す
        for ref in set(plan.state[key].get("waits", [])) - want:
            if ref in have:
                gh([f"{path}/{have[ref]}", "-X", "DELETE"])
        plan.state[key]["waits"] = sorted(want)

    try:
        parallel(order, plan.issues)
        if plan.data.get("project"):
            project(plan)
    finally:
        plan.save()
    verify(plan)


def project(plan):
    """作った Issue だけ、Project に入れて Status と Sprint を書く。進んだ Issue の Status は戻さない。"""
    new = [k for k in plan.issues if plan.state[k].get("new")]
    if not new:
        return
    want = plan.data["project"]
    query = """query($owner:String!,$number:Int!){repositoryOwner(login:$owner){... on ProjectV2Owner{projectV2(number:$number){id
      fields(first:50){nodes{... on ProjectV2SingleSelectField{id name options{id name}}
      ... on ProjectV2IterationField{id name configuration{iterations{id title}}}}}}}}}"""
    board = graphql(query, owner=want["owner"], number=want["number"])["repositoryOwner"]["projectV2"]
    fields = {f["name"]: f for f in board["fields"]["nodes"] if f}

    def value(name, title):
        field = fields.get(name) or {}
        options = field.get("options") or field.get("configuration", {}).get("iterations", [])
        found = [o["id"] for o in options if title in (o.get("name"), o.get("title"))]
        if not found:
            raise Stop(f"Project に {name} の「{title}」が無い")
        return field["id"], {"singleSelectOptionId" if "options" in field else "iterationId": found[0]}

    for key in new:
        parent = bool(plan.children(key))
        values = [value("Status", "Backlog" if parent else want.get("status", "Todo"))]
        if want.get("sprint"):
            values.append(value("Sprint", want["sprint"]))
        item = graphql("mutation($p:ID!,$c:ID!){addProjectV2ItemById(input:{projectId:$p,contentId:$c}){item{id}}}", p=board["id"], c=plan.state[key]["node"])["addProjectV2ItemById"]["item"]["id"]
        for field, chosen in values:
            graphql("mutation($p:ID!,$i:ID!,$f:ID!,$v:ProjectV2FieldValue!){updateProjectV2ItemFieldValue(input:{projectId:$p,itemId:$i,fieldId:$f,value:$v}){projectV2Item{id}}}", p=board["id"], i=item, f=field, v=chosen)
        plan.state[key].pop("new")
        plan.save()


def verify(plan):
    missing = [k for k in plan.issues if k not in plan.state]
    if missing:
        raise Stop("まだ作っていない: " + "、".join(missing))
    keys = list(plan.issues)
    wrong = []
    found = read(plan.ref(k) for k in keys)
    for key in keys:
        ref = plan.ref(key)
        now = found[ref]
        if now["state"] != "OPEN":
            wrong.append(f"{ref}: 閉じている")
        if clean(now["title"]) != clean(plan.issues[key]["title"]) or clean(now["body"]) != plan.body(key):
            wrong.append(f"{ref}: 題名か本文が計画と違う")
        have = {name(i) for i in now["blockedBy"]["nodes"]}
        want = {plan.ref(w) for w in plan.waits(key)}
        if have != want:
            wrong.append(f"{ref}: 待つ順が違う (足りない {sorted(want - have)}・余分 {sorted(have - want)})")
        if not now["parent"] or name(now["parent"]) != plan.above(key):
            wrong.append(f"{ref}: 親が {plan.above(key)} ではない")
    if wrong:
        raise Stop("計画と違う所:\n" + "\n".join(wrong))
    print(f"✅ {len(keys)} 件とも、題名・本文・親・待つ順が計画どおり")
    print("番号:", json.dumps({k: plan.ref(k) for k in keys}, ensure_ascii=False))


if __name__ == "__main__":
    commands = {"check": check, "pull": pull, "apply": apply, "verify": verify}
    if len(sys.argv) != 3 or sys.argv[1] not in commands:
        sys.exit(__doc__)
    try:
        commands[sys.argv[1]](Plan(sys.argv[2]))
    except Stop as stop:
        sys.exit(f"❌ {stop}")
