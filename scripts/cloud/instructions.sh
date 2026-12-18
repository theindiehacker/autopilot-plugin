#!/usr/bin/env bash
# セッションの開始・再開・要約の後に、pstack の場所とユーザーからの指示を Claude に渡す (stdout が文脈に入る)

# pstack の場所 (develop・fix が読む)。autopilot と同じマーケットプレイスのものを先に探す
pstack=""
for g in "$(dirname "$(dirname "${CLAUDE_PLUGIN_ROOT:-/nonexistent/x}")")/pstack" "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/plugins/cache/"*/pstack; do
  pstack=$(ls -d "$g"/*/skills/poteto-mode/SKILL.md 2>/dev/null | sort -V | tail -1)
  [ -n "$pstack" ] && break
done
if [ -n "$pstack" ]; then
  root="${pstack%skills/poteto-mode/SKILL.md}"
  echo "pstack の場所: $root"
  echo "(autopilot の develop・fix が読む。pstack の skill は Skill のツールで呼べないので、${root}skills/<名前>/SKILL.md を Read で読む)"
fi

# ローカルでもクラウドでも出す (autopilot を入れたすべてのセッションに効かせるため)
cat << 'MSG'
ユーザーからの指示:
- 作業の途中の進み具合は、メッセージに書かない。書くのは、ユーザーに聞くことがあるときと、作業を終えたときだけにする。
- ユーザーは、任せている間は画面を見ていない。途中のメッセージは読まれず、文脈を使うだけになる。
- 聞くときは、前のやり取りを読まなくても分かるように、前提・選べる案・おすすめを書く。
- 終えたときは、したこと・確かめたこと・ユーザーがすることを短くまとめる。
MSG

# ここから下はクラウドだけ。ローカルでは出さない
[ "${CLAUDE_CODE_REMOTE:-}" = "true" ] || exit 0

cat << 'MSG'
- 自分の作った PR を claude[bot] のレビューが下書きに戻したときは、指摘を直す (または返信する) push をして CI が通ったら、ユーザーに聞かずに「レビュー可能」に戻してよい (gh api -X POST repos/{owner}/{repo}/pulls/<番号>/ccr/ready_for_review)。
- ほかの人が下書きに戻した PR は戻さない。
MSG
