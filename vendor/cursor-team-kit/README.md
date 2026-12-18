# cursor-team-kit から写した skill

pstack が使う前提の 4 つの skill を、[cursor/plugins](https://github.com/cursor/plugins) の `cursor-team-kit` から写したものです。中身は変えていません。ライセンスは [LICENSE](LICENSE) (MIT) です。

| skill | 使う所 |
|---|---|
| [deslop](skills/deslop/SKILL.md) | 開発の手順 7。差分から、AI が書きがちな余計なものを片付ける |
| [control-ui](skills/control-ui/SKILL.md) | 確かめ役 ([skills/qa/verify.md](../../skills/qa/verify.md))。画面を操作して確かめる |
| [control-cli](skills/control-cli/SKILL.md) | 確かめ役。CLI・TUI を操作して確かめる |
| [verify-this](skills/verify-this/SKILL.md) | 確かめ役。変更の前と後を比べて、主張を確かめる |

- 写した元: `cursor-team-kit/skills/<名前>/SKILL.md`、commit `21fd23b108e61ccfbc99f48a07a3168dbec8e052` (pstack と同じ commit)
- プラグインとして入れないのは、cursor-team-kit に Claude Code 用の作りが無く、入れると 18 の skill と 2 つのエージェントがすべて入るためです (PR を開く・push する skill が、autopilot の決まりとぶつかります)
- `skills/` の外に置くので、autopilot の skill としては出ません。開発と確かめ役が、パスを Read で読みます
- Renovate は、これを新しくしません。マーケットプレイスの pstack の `sha` を上げるときに、同じ commit から写し直します
