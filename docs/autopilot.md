# 🤖 autopilot (Issue からマージまで)

[← README に戻る](../README.md)

`autopilot:ready` が付いた Issue から、人が触らずに PR のマージまで進みます。人がするのは、CODEOWNERS のパスを変える PR の承認と、止まったときの判断です。

## 流れ

| 順 | だれが | すること |
|---|---|---|
| 1 | 人 | Issue を書く。大きければ、子の Issue に分けてもよい (順番があれば、子の間に blocked by を張る)。設計から相談して分けるときは、PC の Claude Code で `/autopilot:plan` を使う (Issue がまだ無ければ、聞き取りから始めて Issue を作る)。分けなくても、ルーティンが 1 つの PR に収まらないと見たら、自分で子に分ける (3)。Sprint の初めに、子の Issue を Sprint に入れて Todo にし、権限のある人 (triage 以上) が `autopilot:ready` を付ける。子に分けた Issue は親に付ければよく、子に 1 件ずつ付けなくてよい |
| 1' | ルーティン | 親に付いたときは、開発はせず、待つ Issue の無い子に `autopilot:ready` を配る (下の「親の Issue から子に配る」) |
| 2 | ルーティン | 起動して、Issue のラベルを確かめる (`autopilot:ready` が無いか `needs-human` があれば、何もしない)。ブランチ `autopilot/<番号>-dev` と、`Closes #<番号>` を入れた Draft PR を作る |
| 3 | ルーティン | 受入条件を Issue にコメントする。技術の迷いは試作して決め、人には聞かない (聞くのは、目的が分からないときと、製品の判断だけ)。1 つの PR に収まらなければ、子の Issue に分けて待つ順を張り、Draft PR を閉じて子に配る (ルーティンが分けた子は、もう分けない。子がすべて完了で閉じると、親も閉じる)。[pstack](https://github.com/cursor/plugins/tree/main/pstack) の poteto-mode が Issue に合う進め方を選び、条件を確かめるテストを書いて失敗するのを確かめてから実装する。レビューに出す前に、差分を片付け (deslop)、pstack の interrogate (複数のモデルで差分を壊しにいく) と `/code-review` で見つけたものを直す |
| 4 | ルーティン | push の前に、コードを書いていない 3 つの確かめ役 (サブエージェント) が、テストと検査を動かし直し、リポジトリの確かめ方の skill でアプリを起動して受入条件を 1 つずつ操作し、差分と PR の本文を突き合わせる。その結果を、PR の本文に動作確認とエビデンスとして書く (これが QA)。push して「レビュー可能」にし、自動マージを有効にして、PR を購読する |
| 5 | GitHub Actions | Claude のレビューが動く。CODEOWNERS のパスを変える PR は、GitHub が持ち主にレビューを頼む。`issue-status.yml` が、PR に合わせて Issue の Status を書く (Draft は In progress、レビュー可能は In review) |
| 6 | ルーティン | Request changes・CI の失敗があると、購読の通知でセッションが起きる。`autopilot:fix` の手順で、レビューの判定を待ってから、別のサブエージェント (pstack の poteto-agent) に「本当に直すべきか・このまま進んでいいか」を判断させ、直して push し、返信する。push の前に、直した差分の大きさに合わせて、確かめ役が確かめ直す。失敗は、原因が PR でなくても、このリポジトリを直せば通るなら直す (lint のルールの変更・新しい脆弱性など)。時間をおけば通るなら (外のサービスの回数の上限など)、すぐに 3 回まで再実行する。どの通知でも、最後に PR がマージに向かっているかを `mergeable_state` で確かめる |
| 7 | GitHub の標準の仕組み | 必須のチェックと必須のレビューがそろうと、自動マージでマージされる |
| 8 | リポジトリ | マージの後は、リポジトリのデプロイの仕組みが動く (デプロイがあるリポジトリだけ)。autopilot は、デプロイを動かさず、確かめません |

ルーティンの持ち主が PR に書いたコメントでは、セッションは起きません (同じアカウントの書き込みは通知されないため)。直してほしいときは、ルーティンの commit の `Claude-Session:` の行のリンクから、そのセッションに直接書いてください。

## ラベル

| ラベル | 付く先 | 付ける人 | 意味 |
|---|---|---|---|
| `autopilot:ready` | Issue | triage 以上の権限がある人 (子の Issue には、ルーティンが配る) | 開発を始めてよい。ルーティンが起動する。親の Issue では、子に配ってよい |
| `needs-human` | Issue・PR | ルーティン | 止まった。人の判断が要る |

## 親の Issue から子に配る

親の Issue (子の Issue のある Issue) に `autopilot:ready` を付けると、ルーティンが、子のうち始めてよいものに `autopilot:ready` を付けます。付いた子は、今までどおり 1 件ずつ、別のセッションで進みます。

| いつ | だれが |
|---|---|
| 親に `autopilot:ready` が付いたとき | 開発のルーティン |
| Issue が閉じたとき (その Issue の親と、その Issue を待っていた Issue の親を配り直す) | 開発のルーティン |
| 1 時間ごと (別のリポジトリの Issue が閉じたときなど、イベントの届かないものを拾う) | 見回りのルーティン |

配るのは、次をすべて満たす子だけです。

- 開いていて、`needs-human` も `autopilot:ready` も付いていない。前に `autopilot:ready` が付いたことも無い (人が外した子には、付け直さない)
- 閉じていない blocked by が無い (別のリポジトリの Issue も数える)
- 子のリポジトリに autopilot が入っている (`.github/autopilot.yml` がある)。子は、親と別のリポジトリにあってもよい
- 親にラベルを付けた人と、子の作者が、子のリポジトリで triage 以上

配った結果 (始めた子・待っている子と、何を待っているか・配らなかった子と理由) は、親にコメントします。何も変わらなかった見回りでは、コメントしません。

- 配るのを止める: 親の `autopilot:ready` を外す
- 止まった子 (`needs-human`) と外された子: 配らない。人が、今までどおり子を再開する
- Sprint: ルーティンは Sprint を書かない。子は、Sprint によらず、待つ Issue が閉じたら始まる
- 子に子があれば、その子にも同じように配る (付くと、その子のリポジトリのルーティンが、その子を親にして配る)

## 止まる条件と、再開のしかた

主に次のときに、`needs-human` を付けて止まり、理由を `<!-- autopilot:needs-human -->` 付きのコメントに書きます。

- Request changes に 3 回応えた後に、また Request changes になった (回数は `.github/autopilot.yml` の `limits.max_fix_rounds`。CI の失敗・コンフリクトの対応は数えない)
- 同じ失敗が 2 回続いた
- Request changes の指摘を残すと、必ず直す害 (`REVIEW.md` の「必ず直す害」) が残る。または、指摘を直すには人が決めたこと (Issue・`REVIEW.md`) を変える必要がある (案を書く)
- 時間をおけば通るはずの失敗が、3 回再実行しても通らない
- ルーティンには直せない失敗がある (別のリポジトリの不具合・シークレットや権限が無いなど)
- レビューを頼み直してから 60 分を過ぎても、レビューが付かない
- PR がマージ待ち (blocked) なのに、待つもの (CI・レビュー) も失敗も見つからない
- Issue があいまいで受入条件が書けないなど、ルーティンが進めない (質問と案を書く)
- 同じ head で、PR が 2 回 Draft に戻された (1 回目は、直すことが無いので「レビュー可能」に戻した)

`needs-human` の付いた Issue・PR では、ルーティンは動きません。再開するには、答えを Issue にコメントし (読まれるのは、権限が triage 以上の人のコメントだけです。`<!-- autopilot:` で始まる、ルーティンが書いたコメントは読みません)、Issue の `needs-human` を外します。続けて、Issue の `autopilot:ready` を一度外してから、付け直します。ルーティンは Issue にラベルが付いたときに起動するので、`needs-human` を外すだけでは起動しません。

起動しなかった Issue と、通知が来ないまま止まった PR は、自動では拾いません (親に `autopilot:ready` が付いた子は、見回りが配ります)。気づいたら、Issue は `autopilot:ready` を一度外してから付け直します。PR は、ルーティンの commit の `Claude-Session:` の行のリンクから、そのセッションに直接書きます。

## 人がすること

| こと | 条件 |
|---|---|
| CODEOWNERS のパスを変える PR の Approve | `/autopilot:setup` が CODEOWNERS を入れたリポジトリだけ。GitHub のレビューの依頼で届く |
| `needs-human` への答え | 止まったとき。Issue にコメントして、再開する |
| `REVIEW.md` の前提を直す | 信頼する人・信頼しない入力・受け入れる危険が、実際と違うとき。setup が調べた事実から書いた既定の値なので、違えば PR で直す (CODEOWNERS の Approve が要る)。Claude のレビューと、開発・対応のルーティンが、デフォルトブランチの版を読む |
| Slack の通知を見る | GitHub の Slack アプリを購読したチャンネルに届く。例: `/github subscribe <owner>/<repo> issues pulls comments +label:"needs-human"` |
| 起動しなかった Issue・止まった PR に気づく | 自動では拾わない。上の「止まる条件と、再開のしかた」のとおり、付け直すか、セッションに直接書く |

## setup の後にすること

`/autopilot:setup` は、`.github/autopilot.yml`・`REVIEW.md`・CODEOWNERS・Issue Status を合わせる `issue-status.yml` (無ければ、Claude のレビューと CI のワークフローも) を入れた PR を作ります。ラベル 2 つと Project は、PR とは別に、同意の後すぐに作ります。次は、画面でしかできないので、手順を案内されてユーザーがします。setup は、PR を作るときに、1 つの一覧にして頼みます。

| こと | 中身 |
|---|---|
| Claude の GitHub App | https://github.com/apps/claude をリポジトリに入れる。Claude のレビューが、PR にレビューを書くために要る。既存の Claude のレビューを使うときも、入っているかを確かめる |
| シークレット | setup が Claude のレビューのワークフローを置いたときだけ。`CLAUDE_CODE_OAUTH_TOKEN` か `ANTHROPIC_API_KEY` |
| GitHub の Slack アプリ | Slack で `/github signin` を打つ。GitHub の側に Slack のアプリを入れてリポジトリを選ぶ。通知先のチャンネルで `/github subscribe …` を打つ |
| Project の Issue の自動の追加 | Project の Workflows の「Auto-add to project」で、リポジトリを選び、条件を `is:issue is:open` にしてオンにする。同じ画面で「Sync with issue status」がオンかも見る |
| Web の環境 | README の「プラグインを入れる」の手順 |

PR がマージされたら、setup が続きを行います。ユーザーが「マージした」と答えるか、PR の状態が `MERGED` になると、setup が `gh` と RemoteTrigger で作ります。ルールセットを先に作ると、この PR も必須のレビューを待つことになります。ルーティンは、デフォルトブランチの `.github/autopilot.yml` を読みます。

| こと | 中身 |
|---|---|
| ルールセット | 必須のチェック (CI のジョブ。必須にできる CI が無ければ無し)・必須のレビュー 1 件・push で古い Approve を取り消す・コードオーナーのレビューを必須にする。自動マージを許可する。ワークフローの既定の権限を読み取りだけにし、Actions が PR を Approve することを禁じる |
| ルーティン | 開発: プロンプトは `/autopilot:develop`、トリガーは `issues.labeled`・`issues.closed`。見回り: プロンプトは `/autopilot:dispatch`、スケジュールは 1 時間ごと。ルーティンは、ログインしている claude.ai のアカウントのものになる |

親の Issue から子に配る仕組みより前に入れたリポジトリでは、開発のルーティンに `issues.closed` のトリガーが無く、見回りのルーティンもありません。PC の Claude Code で `/autopilot:setup` を実行し、手順 8 (ルーティン) だけを行うよう頼むと、足りないものを足します。

## Project

setup は、Issue の状態を見る GitHub の Project `autopilot` を、リポジトリの持ち主 (org か個人) ごとに 1 つ作り、リポジトリをつなぎます。持ち主にもうあれば、つなぐだけです。テンプレートは、theindiehacker の公開の Project [autopilot のテンプレート](https://github.com/orgs/theindiehacker/projects/12) で、`gh project copy` でコピーします。

| ビュー | 出るもの |
|---|---|
| ボード | 今の Sprint の Issue を、Status の列で並べる。カードにラベル (`needs-human` など) が出る |
| すべて | すべての Issue・PR の表 |
| スプリント | Sprint ごとの表。Sprint の振り返りに使う |

Sprint は 1 週間 (水曜始まり) です。人が、Sprint の初めに、子の Issue を Sprint に入れて Todo にし、親の Issue (子のある Issue) に `autopilot:ready` を付けます。開発のルーティンが、待つ Issue の無い子から `autopilot:ready` を配ります (子のない Issue には、直接付けます)。親の Issue は Backlog のまま置きます。

Status は、GitHub の Issue Status と同じ 5 つです。Project の「Sync with issue status」で、Issue Status と Project の Status が同じになります。

| Status | いつ |
|---|---|
| Backlog | Issue が Project に入った。親の Issue は、ずっと Backlog |
| Todo | 人が、子の Issue を Sprint に入れて Todo にした。PR がマージされずに閉じた |
| In progress | 開発のルーティンが Draft PR (`Closes #<番号>`) を作った。PR が Draft に戻った |
| In review | PR が「レビュー可能」になった |
| Done | PR がマージされ、Issue が閉じた |

In progress・In review と、PR が閉じたときの Todo は、setup が置く `issue-status.yml` (GitHub Actions) が、PR に合わせて Issue Status に書きます。`GITHUB_TOKEN` だけで動き、シークレットは要りません。開発のルーティンは、Status を書きません。

## 注意

- これらのツールで検出できない脆弱性もあります。
- 受入条件の確かめ (QA) は、コードを書いていない確かめ役 (同じセッションのサブエージェント) が行い、ルーティンが PR の本文に書きます (受入条件ごとのエビデンスが付きます)。確かめ役は、リポジトリの確かめ方の skill (`.claude/skills/verify-<アプリ>/`) でアプリを操作します。この skill が無いリポジトリでは、ルーティンは止まります。ルーティンは、この skill (`.claude/` の下で、CODEOWNERS の持ち主の承認が要る) を変えません。機能の一覧のずれは、PR の `## 判断の記録` の `確かめ方の skill:` の行に残るので、ときどき人が pstack の maintain-verification-skill で直してください。
- 必須にできる CI が無いリポジトリでは、必須のチェックが無いので、CI の結果を待たずに、Claude のレビューの承認だけで自動マージされます。
- 公開リポジトリでは、だれのコメントも、自動モードのルーティンのセッションに入ります。autopilot のリポジトリだけに届く、自動化専用の GitHub アカウントを使うことを勧めます。
- Terraform の apply がマージで動くリポジトリでは、CODEOWNERS の Approve の後に、取り消せない操作が自動で走ります。apply を、手動のワークフローか別のリポジトリにすることを勧めます (setup は案を出すだけで、作りません)。
- デプロイは、autopilot ではなく、リポジトリのデプロイの仕組みが動きます。autopilot は、デプロイを動かさず、確かめません。デプロイの失敗は、GitHub の Slack アプリの購読 (`/github subscribe <owner>/<repo> workflows:{event:"push" branch:"<デフォルトブランチ>"}`) で知らせられます。成功も届くので、`needs-human` とは別のチャンネルで購読します。
