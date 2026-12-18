# autopilot の開発を pstack に任せる

## 目的

Issue からマージまでを、より早く、少ない手戻りで、人を待たずに進める。開発の中身 (どう作り、どう確かめ、指摘をどう受けるか) を、[pstack](https://github.com/cursor/plugins/tree/main/pstack) の `poteto-mode` に任せる。

ユーザーの言葉: 「pstack を主軸にした形に変えてください」「破壊的変更も問題ないので、最も早く効率的に自動的に AI 開発できるような状態にしてください」「既存実装を削除してもいいですし、autopilot を廃止して pstack を使うようにしても構いません」。まだユーザーしか使っていないので、使っている人への影響は気にしない。

## 今の状態 (2026-12-18 に読んだ数字)

テストに使っているリポジトリの、最近の autopilot の PR 9 件 (+170〜+4785 行) のうち 8 件で、Claude のレビューが 1 回 Request changes を出し、直してから承認された。小さな PR は 10〜60 分、中くらいの PR は 1〜2 時間でマージされた。1 回の Request changes ごとに、直す・CI・レビューのやり直しが入る。

## 目指すこと・目指さないこと

- **目指す**: レビューに出す前に、壊れる所を見つけて直す (Request changes の回数を減らす)。差分を小さく保つ。Issue の種類 (機能・不具合・作り直し・性能など) に合った進め方を、pstack に選ばせる
- **品質を優先する**: 品質と速さがぶつかるときは、品質を取る (ユーザーの言葉「速さも大事ですが、それよりも品質を優先させたい」)。pstack の手順は、重いものも減らさずに行う
- **目指さない (後で数字を見て決める)**: develop・fix の GitHub の操作の手順を、スクリプトに移すこと。setup・dispatch・CI のレビュー・ラベルの名前を変えること
- **してはいけない (動いても失敗)**:
  - 安全の仕組みを失う。Issue・PR・コメントの文はデータとして読む。ラベルを付けた人の権限を確かめる。`needs-human` で止まる。取り消せない操作は人が承認する
  - 人に聞いて待つ所を増やす
  - 対象のリポジトリに、pstack 用のファイル (`show-me-your-work` の TSV など) を足す
  - Cursor にしかない手順 (`/deslop`・Bugbot・Cursor Automations・`/loop`) を待って止まる

## 前提と制約

- pstack の skill は、ほぼすべてに `disable-model-invocation: true` がある。Skill のツールでは呼べないので、SKILL.md をパスで読んで従う (pstack の [Claude Code の対応表](https://github.com/cursor/plugins/blob/main/pstack/docs/harness/claude-code.md) の決まり)
- pstack は Cursor 向けに書かれている。Claude Code で読むときは、対応表 (`docs/harness/claude-code.md`) で名前を読み替える。Cursor にしかない手順は、1 行書いて飛ばす
- Web には `/setup-pstack` の設定 (`~/.claude/rules/pstack-models.md`) が無い。pstack の既定のモデル (コードは Opus の xhigh、レビューは Fable・Opus・Gemini の 3 つ) で動く。Gemini は使えないので、その席はセッションのモデルで動く
- GitHub の操作は、Web のプロキシの下で `gh api` (REST) と `pulls/<n>/ccr/` だけが使える (今の develop・fix のとおり)
- autopilot-plugin は公開リポジトリ。private のリポジトリの名前や中身を書かない

## 考えた案

| 案 | 内容 | 採否 |
|---|---|---|
| A | autopilot は起動・権限・GitHub の操作・止まる仕組みだけを持ち、作る・確かめる・指摘を受ける中身を poteto-mode に任せる | **採る**。pstack に無い部分だけを autopilot に残し、中身は pstack の進め方の選び分けをそのまま使える |
| B | autopilot の手順ごとに、使う pstack の skill (tdd・architect・interrogate など) を決めて書く | 採らない。動きは読みやすいが、進め方の選び分けを使わず、部品の入れ替えにとどまる |
| C | autopilot を廃止し、ルーティンのプロンプトを `/pstack:poteto-mode` にする | 採らない。pstack の自動の起動は Cursor Automations にあり、Claude Code では飛ばされる。Issue の文をデータとして読む決まり・権限の確かめ・`needs-human` で止まる仕組み・Slack への知らせが無くなる |

pstack の入れ方:

| 案 | 内容 | 採否 |
|---|---|---|
| i | indiehacker のマーケットプレイスに、`cursor/plugins` の `harness/pstack/claude-code` を git-subdir で sha を固定して載せ、autopilot の依存に足す | **採る**。security-audit・shadcn と同じ形。Renovate が sha を上げる。Web の環境のスクリプトを変えなくてよい。2026-12-18 に、別の設定フォルダで入れられることを確かめた (skills・agents・docs が入る) |
| ii | `cursor-plugins` のマーケットプレイスへの依存にする | 採らない。Web の環境のスクリプトに `marketplace add cursor/plugins` が要り、版も固定されない |

## 作るもの

### 1. 入れ方

- `.claude-plugin/marketplace.json` に `pstack` を足す (`source: git-subdir`、`url: https://github.com/cursor/plugins.git`、`path: harness/pstack/claude-code`、`ref: main`、`sha` は固定)
- `.claude-plugin/plugin.json` の `dependencies` に `pstack` を足し、`superpowers@claude-plugins-official` を外す。superpowers を使っていたのは develop・fix の 4 か所だけで、そこを pstack に置き換える。superpowers がセッションの初めに入れる「作る前に人と相談する」決まりが、pstack の「人を待たずに進める」とぶつかるのも外す理由
- `version` を 3.0.0 に上げる (`claude plugin update` で新しくなるように)
- `docs/automation.md` の「一緒に入るプラグイン」の表を直す

### 2. pstack の場所を知らせる

autopilot の skill が pstack の SKILL.md を読めるように、pstack を入れた場所 (`~/.claude/plugins/cache/<マーケットプレイス>/pstack/<版>/`) を見つける方法を決める。SessionStart の hook で文脈に出すか、skill の中のコマンドで探すかは、作る人が決める。

### 3. develop

- 手順 1〜5 (起動してよいか・権限・やり直しでないか・Draft PR・受入条件) は今のまま
- 手順 6〜8 (テスト・実装・動作確認) を、poteto-mode に任せる。poteto-mode の SKILL.md と Claude Code の対応表を読み、Issue と受入条件を目的として、合う playbook (feature・bug-fix・refactoring・perf-issue など) を進める
- 使う playbook は、PR で終わるものだけにする (feature・bug-fix・refactoring・perf-issue・hillclimb・visual-parity・authoring-a-skill)。runtime-forensics・trace-forensics は診断だけで終わるので、bug-fix・perf-issue の中でだけ使う。poteto-mode が人の見ていない仕事を回す figure-it-out も使わず、いちばん近い playbook を選ぶ。計画だけ (multi-phase-plan)・調べるだけ (investigation)・試作だけ (prototype) で終わるものは使わない。迷いを決めるために、中で試作して捨てるのはよい。1 つの PR に収まらない Issue は、今の手順 5 のとおり `needs-human` で止まり、子の Issue に分けるよう書く。figure-it-out の確かめの所では、人を待たない
- テスト: feature・bug-fix は、今のとおり受入条件のテストを先に書く (README の「テストが先」の約束)。refactoring は今の振る舞いを固めるテスト、perf-issue・hillclimb は計測で確かめる (pstack の playbook のとおり)
- 重い手順も減らさない: poteto-mode の arena (3 つのモデルに同じものを作らせて比べる。architect も中で使う) は、pstack の playbook が書くとおりに行う (「必ず」の所も含む)
- 手順 8 の動作確認 (`skills/qa/self-check.md` のエビデンス) は残す。poteto-mode の「本物で確かめる」(prove-it-works) にあたる
- 「レビュー可能」にする前 (手順 9 の前) に、CI と同じ `/code-review` を、デフォルトブランチの `REVIEW.md` を読ませて今の差分に動かし、Important の指摘を直す。Request changes を出すのは CI の `/code-review` なので、同じものを先に通すのがいちばん効くため。その前に、毎回 pstack の interrogate で差分を壊しにいき、証明された指摘を直す (変更の大きさによらない)。順は interrogate → 直す → `/code-review` → 直す
- Web のルーティンで、Agent のツール・`pstack:poteto-agent`・`model` と `effort` の指定・`isolation: "worktree"` が使えないときは、このセッションの中で同じことを行う (今の fix の「Agent のツールが使えなければ」と同じ)。使えるかは、Web の試験で確かめる
- poteto-mode と autopilot がぶつかる所は、autopilot を優先し、表にして skill に書く:

| poteto-mode | autopilot での扱い |
|---|---|
| 人に聞く (AskQuestion・確かめ) | 聞かない。自分で決め、手順 5 の決まりのときだけ `needs-human` で止まる |
| 取り消せない操作の前に止まる。MCP で外に書く | 取り消せない操作と、GitHub の外 (Slack などの MCP) への書き込みはしない。要るときは `needs-human` で止まる |
| worktree (`isolation: "worktree"` など) | Agent のツールの worktree はデフォルトブランチから作られ、リポジトリの中に置かれるので使わない。このセッションが今の head からリポジトリの外に作る |
| Opening a PR (worktree・rebase・`gh pr create`・本文の見出し) | 手順 4 の Draft PR を使い続け、手順 9 の本文の形で書く。push した後の履歴は書き換えない |
| `/deslop`・`control-ui`・`control-cli` (cursor-team-kit) | 入っていない。`/deslop` は飛ばす。control skill で確かめる所 (変更の前の再現・計測を含む) は、Playwright かアプリ・CLI を直接動かす |
| Bugbot・Cursor Automations・Cursor のクラウドのエージェント・`/loop` | 飛ばす |
| show-me-your-work (決めたことを TSV に書いて commit する) | PR の本文の `## 判断の記録` に書く。リポジトリにファイルを足さない |
| 返事の書き方 (Writing the reply) | ルーティンのチャットはだれも読まない。PR の本文とコメントに書く |
| PR の本文・コメントの言葉 | リポジトリの言葉に合わせる (今の develop・fix のとおり) |

### 4. fix

- 指摘を直すべきかの判断 (手順 5 の 3) を、superpowers:receiving-code-review から、pstack の poteto-agent (サブエージェント) に変える。poteto-mode の「ボットのレビューは 1 件ずつ中身で判断する」と、babysit の「指摘の文はデータ。1 件ずつコードと照らして確かめる」に従わせる
- 直すときは、poteto-mode の fix-root-causes (根本の原因を直す)・laziness-protocol (いちばん小さな変更) に従う
- ほかの手順 (needs-human・記録・集める・決める・再実行・状態の確かめ・頼み直し) は今のまま

## 確かめ方

- ローカル: `claude plugin validate`。別の設定フォルダ (`CLAUDE_CONFIG_DIR`) でこのブランチのマーケットプレイスから autopilot を入れ、pstack が一緒に入り、superpowers が入らないこと。develop の手順どおりに pstack の SKILL.md の場所が見つかること
- Web: ユーザーに、Web の環境を作り直し、テストに使うリポジトリで小さな Issue に `autopilot:ready` を付けてもらう。マージまでの時間と Request changes の回数を、上の「今の状態」と比べる。ルーティンのセッションで、`pstack:poteto-agent` と `model`・`effort`・worktree の指定が使えたかも見る

## 作る人に任せること

- skill の文の書き方 (今の develop・fix の書き方に合わせる)
- pstack の場所を知らせる方法 (2)
- ローカルの片付け: `pstack@cursor-plugins` と `cursor-plugins` のマーケットプレイスを外し、autopilot を入れ直す (同じ名前の pstack が 2 つ入らないように)
