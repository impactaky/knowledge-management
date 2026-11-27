---
name: order
description: 着手を決めたGit実装を元セッションで整理して1つのorder Markdownにまとめ、Herdrの隔離worktreeでfreshな実装Agentへ直接promptし、同じAgentへ差し戻しながら検収まで回す。ユーザが「orderして」「仕様書に切って」「発注して実装まで回して」と依頼したとき使う。Herdr名前付きdaemonに接続できない環境、repoなし、未分類の思いつき、調査には使わない。
---

# /order — 設計とreviewからHerdr実装まで回す

一つの自己完結したorderをHerdr名前付きsession上のfreshな実装Agentへ直接渡し、元セッションが成果物を検収する。実装者とnative引数は、orderごとの明示指定を最優先し、指定がなければorder skill所有のconfig（このSKILL.mdと同じdirectoryにある`scripts/resolve-config.py`が解決する`order.toml`）で設定した候補または既定のHerdr `kind`と引数配列から解決する。利用者がmodelやCLIを名前で示したときは、設定済み候補を一意に照合してからその候補を解決する。`[route]`を有効にした利用者configでは、明示指定も名前指定もないorderの実装者をcapability-routerで選び、configの変換表でHerdrの`kind`とnative引数にする。orderはHerdr対応kindの固定リストやmodel・effortの意味、providerが持つ利用可能model一覧を所有せず、解決した値を`herdr agent start`へ渡す。file-based Agent Exchange、queue、scheduler、progress channel、独自のdurable tracker、新規常駐サービスは使わない。

Delivery Coordinationの語彙（Proposal、Design Confirmation、Implementation Authorization、Order、Review Boundary、Worklog Binding）は shared-rules の `modules/delivery-coordination/CONTEXT.md` を正本とする。Worklogの配置・識別・引き渡し・保持の共通契約は shared-rules の `docs/worklogs.md` を正本とし、本skillはorder固有のtask directory確定、`order.md`、kind別のCLI permission準備、起動、worker例外、検収だけを定める。設計への合意はImplementation Authorizationを含まず、本skillは明示的な実装依頼と実行計画の承認が揃ったときだけ起動する。

## 1. worklog_dirを確定してorderを書く

`grill-federated` skillを読み、承認済み設計ではgrillを省略する。それ以外はコードで分かる事実を調べ、未確定の設計判断を詰める。独立した質問は同じroundにまとめ、依存する質問は次のroundへ回す。共有理解の確認を承認として扱う。

親sessionがこのtaskに使っている作業ログtask directoryを、絶対pathのshell変数`worklog_dir`として先に確定する。`AGENT_WORKLOG_DIR`が設定されていればそれを使い、親が別途確定した絶対pathがあればそれを使う。どちらもなく、解決したconfigの任意の`[worklog] root`からtask directoryを一意に決められるときだけそれを使う。store名やrepository名から保存先を推測せず、暗黙のprivate pathを持たない。directoryを作成して親から書き込めることを確認するまで、order文書の作成と実装Agentの起動をしない。確定できない場合はblockerとして停止する。確定した`worklog_dir`の絶対pathをContextへ記録する。

確定したworklog directoryへ`order_path="$worklog_dir/order.md"`として、会話履歴のない実装Agentが実装と完了判定をできる自己完結した本文を書く。`tasks/`へorder Markdownを作らない。order文書はtask worklog directoryの`order.md`に一つだけ置く。一つのorderに必要な実装・test・docsを含め、自動的に複数orderへ分けない。親sessionはHerdrを起動する前に`order_path`が存在し読み書き可能であることを確認する。

```markdown
# <order名>

## Goal

なぜ行うかと、完了時に実現している状態。

## Context

- 実装repositoryの絶対path
- 実装者の明示指定（任意）。指定する場合はHerdr `kind`とnative引数配列。省略時の既定値は必ずorder skill所有のconfigの`[implementation]`（inlineの`kind`/`args`または`[implementations.<name>]`への`name`参照）から読み、明示指定も有効なconfigもなければ起動前に停止する
- 親sessionが確定した作業ログtask directory（`worklog_dir`）の絶対path（`AGENT_WORKLOG_DIR`と同値）と、order文書の絶対path（`order_path`＝`worklog_dir/order.md`）
- 現状と変更後の振る舞い
- 参照するコード・文書・用語
- 確定した判断、制約、非対象

## Work

- 必要な実装

## Acceptance criteria

- [ ] 成果物に対してtrue/falseで判定できる条件

## Verification

- 実行するtest・checkと確認方法
```

ユースケース文書（利用者、目的、基本シナリオ、確かめること）があるtaskでは、その場所と要点をContextに書き、範囲のユースケースの「確かめること」をAcceptance criteriaへそのまま写し、「実行するもの」をVerificationに書く。Workには、期待する結果を変える必要が出たら変えずにblockerとして返すことを入れる。

## 2. Herdr sessionでfreshな実装Agentを起動する

依頼元がHerdr pane内かどうかを`HERDR_ENV`だけで判定しない。Herdr CLIはpane外からも名前付きdaemonへ接続できる。最初に解決済みsession名で`herdr --session <session> api snapshot`を実行し、CLIが存在して対象daemonへ接続できることを確認する。接続できなければ、CLI欠落・Unix socket未共有・daemon停止などの具体的なblockerを報告して停止し、file-based Agent Exchangeへfallbackしない。session名は明示指定、なければconfigの`[herdr] session`、どちらもなければ既定の`agent-exchange`を使う。

依頼元の実行場所は問わず、実装側をその名前付きsessionへ作る。以後、実装側を操作するすべてのHerdr commandに`--session <session>`を付ける。

実装Agentを起動する前に、`order_path`のorder文書が存在し親sessionから読み書き可能であること、`worklog_dir`が作成済みで書き込めることを再確認する。欠ける場合は起動せずblockerとして停止する。

### 実装者をconfigから解決する

order開始時に実装者とnative引数を一度だけ解決し、結果をContextへsnapshotとして記録する。以後は記録済みの`kind`と引数を使い、進行中のconfig変更を反映しない。選択の優先順位は次のとおり。

1. 当該orderで利用者が明示した`kind`とnative引数の組。明示指定は組全体を一回限りで置き換え、`kind`だけを指定した場合は引数を空とし、別kindのconfig引数を持ち越さない。明示指定はdefaultではなく一回限りの上書きであり、configの参照も検証も要求しない（configがなくても明示指定した値を使える）。
2. 明示指定がなく、利用者がmodelやCLIを名前で示した場合は、設定済み候補から名前で選ぶ。`resolve-config.py --list`で候補を列挙し、要求された名前・modelを一意な候補へ照合して`--implementation <name>`で解決する。`--list`と`--implementation`は同時に使わない。一意に照合できないときはnative引数を推測せず、候補も黙って選ばず、親sessionで利用者へ確認する。`--list`はproviderへ問い合わせずagentも起動しない。この経路は既定の有無に依存せず、`[implementations]`だけのconfigでも列挙と明示選択ができる。
3. 明示指定も名前指定もなく、configの`[route] enabled = true`のときは、capability-routerで実装者を選ぶ。routerの利用はoptional capabilityであり、`[route]`を省略または無効にしたconfigはこの段階を飛ばして既定`[implementation]`へ進む。選び方とblockerの条件は下の「routerで選ぶ手順」に従い、選べないときは既定や別の候補へ黙って切り替えない。
4. どの候補も名前で要求されていない場合は、configの既定`[implementation]`を使う。configの所在は明示的な`ORDER_CONFIG`、次に`${XDG_CONFIG_HOME:-$HOME/.config}/knowledge-management/order.toml`の順で解決し、対象実装repositoryには依存しない。`kind`はHerdrへ渡すkind、`args`は順序を保った文字列配列。configが存在しない場合、または既定が定義されていない場合は、既定解決として起動前にblockerとして停止し、skill本文の既定値へ戻さない。雛形は同じdirectoryの`config.example.toml`に置き、実利用configはrepositoryへcommitしない。

#### routerで選ぶ手順

capability-routerはoptionalな依存で、order skillはrouterの公開CLIの形だけに依存し、router本体や利用者の実configの変換表を変更しない。公開repositoryは https://github.com/impactaky/capability-router 。

1. capability-routerのskillの手順に従い、orderのGoalとWorkから能力定義の全項目の要求levelを見積もる。見積もりが終わるまでrouterのmodel表を見ない（capability-routerのskillの規則）。
2. `capability-router route --levels <全項目> --mode <config の [route] mode> --label <orderのslug> --print-log-id "<orderのGoal>"`を呼ぶ。stdout 1行は`<config> <service> <log-id>`で、logを書かなかったときのlog-idは`-`。選べないときは終了コード1でstderrにエラーを返す。
3. `resolve-config.py --route <config> <service>`で`kind`と引数に変換する。
4. Contextに、選択元`route`、全項目のlevel、mode、routeの出力（config、service、log-id）、変換した`kind`と引数、configのpathを記録する。
5. capability-routerが無い・終了コードが0でない・変換表に無いconfig/serviceのときは、起動前にblockerとして停止する。既定の`[implementation]`や別の候補へ黙って切り替えない。

routerのサービスidの一覧はorder skillに固定せず、configの変換表に無いidはblockerとして停止する。`[route]`を有効にしないときはrouterを呼ばず、優先順位4の既定`[implementation]`を使い、kind別の起動準備を含めてこれまでと同じに動く。

configは既定の`[implementation]`と、任意の名前付き候補`[implementations.<name>]`を持つ。候補の名前は空でなく空白を含まないTOMLキー。`label`は任意の非空文字列で、省略すると名前を既定値にする。`kind`は非空文字列、`args`は順序を保った文字列配列。`[implementation]`の既定はinlineの`kind`/`args`か、`[implementations.<name>]`を指す`name`参照のどちらか一方だけにする。両方を書いた混在、存在しない`name`、空の名前・`label`・`kind`、文字列配列でない`args`は起動前にblockerとして停止する。inline既定と名前付き候補は共存でき、その場合も`--list`は候補を返し、`--implementation`はinline既定を上書きする。候補は利用者が設定した実装の選択肢であり、providerが持つ利用可能model一覧でも、order組み込みの候補でもない。未知の`kind`やnative model識別子もそのまま渡す。

```toml
[implementation]
name = "fast-code"

[implementations.fast-code]
label = "Example fast coding model"
kind = "example-cli"
args = ["--model", "example-model"]

[implementations.reasoning]
kind = "another-cli"
args = ["--model", "another-example-model", "--effort", "high"]
```

解決とschema検証は、このSKILL.mdと同じdirectoryの`scripts/resolve-config.py`を実行して一貫して行い、機械可読なsnapshotを得る。全操作で全ての候補と既定を検証し、`kind`が空でない文字列であること、`args`が文字列配列であることを確認する。configが存在しない、または存在して不正なTOML、`[implementation]`も`[implementations]`もない、混在した既定形式、存在しない既定参照、不正な候補表、空の名前・`label`・`kind`、文字列配列でない`args`のいずれかである場合は、起動前にblockerとして停止する。ただし`[implementations]`があり既定だけがないconfigは、列挙と明示選択が成功し、既定解決だけが「既定がない」としてblockerになる。`--implementation`で指定した名前が存在しない場合もblockerとして停止し、既定や別候補へfallbackしない。`kind`がHerdrと対象CLIに受理されるかの判断はHerdrとCLIを正とし、orderはkind候補の固定リストを持たない。modelやreasoning effortの意味もorderは解釈せず、利用者がnative引数で指定した値だけを渡す。

任意の`[context] project_rules`は、初回worker promptに注入するproject別ルール本文の絶対pathテンプレートである。placeholderは`{repo}`だけを許し、`--repo`に渡したpathを実path化したbasenameへ展開する。相対path、`{repo}`以外の`{...}`、非文字列、tableでない`[context]`は、config読込で全操作共通に検証され、起動前にblockerとして停止する。`build-prompt.py`は展開後のファイルが無ければrules節を省いてstderrにnoticeを出し、存在するが読めなければ停止する。`project_rules`は解決前のテンプレート文字列のまま、未設定なら`null`としてsnapshotに含まれる。

```toml
[context]
project_rules = "/absolute/path/to/project-rules/{repo}.md"
```

任意の`[env] inherit`は、実装Agentを起動する前にroot paneのshellへ引き継ぐ環境変数名の文字列配列である。名前は空でなく、空白と`=`を含まず、重複せず、必須の`AGENT_WORKLOG_DIR`を含まない。`[env]`がtableでない、`inherit`が文字列配列でない、名前が空か空白か`=`を含む、名前が重複する、`AGENT_WORKLOG_DIR`を含む場合は、全操作で起動前にblockerとして停止する。`[env]`を省略すると引き継ぐ変数は無い。名前も値もorderは既定を持たず、存在確認や意味の解釈をしない。

```toml
[env]
inherit = ["CLAUDE_CONFIG_DIR"]
```

明示指定も名前指定もなく`[route] enabled = true`のときは、`resolve-config.py --route`でrouterの組を解決する。`[route]`は次の形をとり、全操作で`resolve-config.py`が検証する。

```toml
[route]
enabled = true            # 省略時 false。bool 以外はエラー
mode = "balanced"         # 省略時 "balanced"。cheap / balanced / best 以外はエラー

[route.services]          # router のサービス id → Herdr kind。値は空でない文字列
example-service = "example-kind"

[route.configs."example-config"]   # router の config id → サービス id ごとの native 引数 (文字列配列)
example-service = ["--model", "example-model"]
```

`enabled = true`なのに`[route.services]`か`[route.configs]`が空の場合、`[route.configs.<id>]`が`[route.services]`に無いサービスを参照する場合、その値が文字列配列でない場合は起動前にblockerとして停止する。`--route <config> <service>`は既存の`--implementation`と同じ形のsnapshotを、`source = "route"`、`implementation`と`label`を`null`、追加の`route_config`と`route_service`のkey付きで返す。`[route]`が無いか`enabled = false`の場合、変換表に無い組の場合、`--list`や`--implementation`と同時に使った場合はエラーとなり起動前に停止する。`[route]`が無いconfigの`route`は`enabled = false`、`mode = "balanced"`として扱う。

Contextへは選択元（明示指定 / config / route）と、configから解決した場合は選択した候補名`implementation`と`label`、解決した`kind`、順序を保った引数配列、解決したconfigの絶対pathを記録する。routeで解決した場合は全項目のlevel、mode、config、service、log-idと、変換した`kind`と引数も記録する。inline既定を使った場合は`implementation`と`label`を`null`として記録する。snapshotには`inherit`（configの配列をそのまま順序を保って）と`env`（`inherit`の各名前のうち、`resolve-config.py`を実行したprocessの環境で設定されていて空文字列でないものを名前→値にしたobject）も含まれ、`[env]`が無ければ`inherit`は`[]`、`env`は`{}`になる。選択はorder開始時に凍結し、進行中のconfig変更を反映しない。

実装対象がGit repository rootであることと、開始commitを確認する。次のcommandで隔離worktreeを作り、JSONからworkspace ID、root pane ID、worktree pathを読む。IDやpathを推測しない。

```bash
herdr --session <session> worktree create \
  --cwd <repo> \
  --branch order/<slug>-<timestamp> \
  --base <commit> \
  --label <repo>:<slug> \
  --no-focus
```

Agent名はworkspace IDをASCII lowercaseへ正規化してから`order-<lowercase-workspace-id>`のように32文字以内で一意にし、root paneでfreshな実装Agentを起動する。workspace ID自体はHerdrから得た元の値を保持し、Agent名だけを正規化する（HerdrのAgent名は小文字英数字・`-`・`_`だけを受け付ける一方、workspace IDには大文字が入り得る）。

起動前にroot paneのshellへ、shell-escapeした`worklog_dir`を`AGENT_WORKLOG_DIR`としてexportする。続けて、解決済みsnapshotの`env`にある各`名前=値`の対も同じ経路でexportする。値は検証も解釈もせずそのまま渡し、`inherit`に列挙されていても未設定または空文字列だった名前はexportしない。export投入に失敗した場合は、実装者のkindを問わず起動しない。このexportはkindを問わず行い、`env`を使わない実装者には無害である。値が使えない場合（login未了やdir不在など）はorderが起動前に検証せず、起動後の`blocked`として既存の手順で診断する。下の`snapshot_env`は、解決済みsnapshotのJSONの`env` object（名前→値）を読み込んだbashの連想配列である。

```bash
printf -v export_worklog_dir 'export AGENT_WORKLOG_DIR=%q' "$worklog_dir"
herdr --session <session> pane run "$pane" "$export_worklog_dir"
for inherit_name in "${!snapshot_env[@]}"; do
  printf -v export_inherited 'export %s=%q' "$inherit_name" "${snapshot_env[$inherit_name]}"
  herdr --session <session> pane run "$pane" "$export_inherited"
done
```

### 起動commandとorder必須準備

起動するのは解決済みの実装者だけである。検証済みの利用者引数`args`とkind別の必須引数を合成した最終引数配列`final_args`を作り、`herdr agent start`のnative引数へそのまま渡す。shell command文字列を組み立て直さず、文字列の再評価や再分割も行わず、配列の各要素を一つの引数として渡す。

合成の前に、必須引数と同じoptionを利用者が単一値で指定して矛盾する場合、または必須の安全引数を打ち消す場合は、黙って上書きせず起動前にblockerとして停止する。

- OpenCode (`kind = "opencode"`): 必須native引数はないため、`final_args`は検証済みの利用者引数と同じ。`--add-dir`がないため、起動paneの`OPENCODE_CONFIG_CONTENT`へ`permission.external_directory`の作業ログtask directoryの絶対pathとその配下（`<worklog_dir>/**`）を`"allow"`として追加し、shell-escapeしてexportする。既存のinline設定やpermission規則がある場合は保持してmergeし、exportに失敗した場合は起動しない。これは起動sessionだけの設定とし、グローバル設定は変更しない。`--auto`は付けない。設定の扱いは[OpenCode Config](https://opencode.ai/docs/config/)、外部directoryの指定は[OpenCode Permissions](https://opencode.ai/docs/permissions/#external-directories)に従う。
- Codex (`kind = "codex"`): 検証済みの利用者引数へ必須引数`--add-dir "$worklog_dir"`を合成したものを`final_args`とする。
- Claude Code (`kind = "claude"`): 検証済みの利用者引数へ必須引数`--add-dir "$worklog_dir"`を合成したものを`final_args`とする。permission modeとsandboxは利用者の設定を引き継ぎ、別modeへ黙って変更しない。`--dangerously-skip-permissions`、`--allow-dangerously-skip-permissions`、`--permission-mode bypassPermissions`（`=`形式も含む）は起動前に拒否する。追加directoryにも現在のpermission modeが適用される（[Claude Code Permissions](https://code.claude.com/docs/en/permissions#working-directories)）。
- Cursor (`kind = "cursor"`): `--add-dir`、`--sandbox`、`--trust`に対応したCursor Agent CLIを使う。検証済みの利用者引数へ必須引数`--add-dir "$worklog_dir" --sandbox enabled --trust`を合成したものを`final_args`とする。`--trust`は新しいworktreeで起動時に出るworkspace信頼の確認を省く。確認中に届いたpromptは処理されず`agent_prompt_stalled`になるため必須とする。既存の`--trust`は矛盾しない。`--force` / `-f` / `--yolo`、および`enabled`以外の`--sandbox`（`=`形式も含む）は起動前に拒否する。既存の`--sandbox enabled`は矛盾しない。HerdrがCursor Agentを起動するためnative引数に`agent`を重ねない。CLIが必須optionを受理しなければ起動失敗として停止し、sandbox無効化や別kindへfallbackしない。公式の[CLI Parameters](https://cursor.com/docs/cli/reference/parameters)と、導入済みAgent CLIの`--help`を正とする。
- agy (`kind = "agy"`): 利用者のグローバル設定がterminal sandboxとproceed-in-sandboxを有効にしていることを前提とし、異なる場合は起動前に親sessionで確認してworkerにグローバル設定を変更させない。検証済みの利用者引数へ必須引数`--add-dir "$worklog_dir" --mode accept-edits --sandbox`を合成したものを`final_args`とする。sandbox内のコマンドは実行範囲に基づいて自動許可し、sandbox外での実行は承認対象として扱う。`--dangerously-skip-permissions`は付けず、利用者引数に含まれる場合も起動前に停止する。
- その他のkind: 専用準備を推測せず、`final_args`は検証済みの利用者引数と同じ。workerは実装前に`AGENT_WORKLOG_DIR`へ書けることを確認し、書けなければblockerとして返す。

`final_args`が空のときはnative引数delimiter `--`を付けない。

```bash
# final_args が空でない場合
herdr --session <session> agent start \
  "$agent" --kind "$kind" --pane "$pane" --timeout 300000 -- "${final_args[@]}"

# final_args が空の場合
herdr --session <session> agent start \
  "$agent" --kind "$kind" --pane "$pane" --timeout 300000
```

worktree integration直後の`agent_pane_busy`だけは、同じ`agent start`を最大60秒再試行してよい。他の起動失敗では`order_path`のorder文書とworktreeを残して停止し、別のkind・model・実装者へ自動fallbackしない。

初回promptは、`order_path`の`order.md`本文だけでなく、同じdirectoryの`scripts/build-prompt.py`が組み立てる固定前置きとproject rulesを含める。file pathだけをworkerへ渡して読ませる方式にせず、本文をpromptへ含める。前置きは、応答Agentを、連合解決と設計を完了した親sessionから自己完結したorderを受け取る **order implementation worker** と明示し、外部contextの制限、`AGENT_WORKLOG_DIR`の確認を含む作業ログ規則、汎用の作業既定を定める。前置きの本文は同じdirectoryの`worker-prompt.md`を正とし、このSKILL.mdには重複させない。親sessionが知るべき事実は、workerがorder・対象repositoryのinstructions・project rules・orderが明示的に参照する文書だけを外部contextとし、orderが明示的に要求しない限り`get_catalog`や`federation_search`を呼ばないこと、必要な外部Packageがorderに欠けるときは自律的に連合を探索せずblockerとして親sessionへ返すことである。対象repository内のcode・test・docsを調べる通常の実装作業はこの制限に含まれない。

Agentはこのorder専用とし、元セッション以外からpromptしない。

## 3. Background terminalで待ち、同じcommandの結果を回収する

初回のpromptは、同じdirectoryの`scripts/build-prompt.py`で組み立て、そのstdoutを`scripts/prompt-wait.py`へpipeで渡す次の一つのcommandで送り、Background terminalへ預ける。`build-prompt.py --order "$order_path" --repo <repo>`は、`worker-prompt.md`の前置き、解決済みconfigの任意`[context] project_rules`（あれば展開後の本文）、`order_path`の`order.md`本文をこの順で連結し、同じ内容を`order_path`と同じdirectoryの`prompt.md`へ保存してからstdoutへ出す。`--repo`にはworktreeではなく元のrepository rootを渡し、`{repo}`はその実path basenameへ展開する。configは`--config`、`ORDER_CONFIG`、XDG、HOMEの順で解決し、configファイルが無ければrulesなしで続行してstderrにnoticeを出す。configが存在して不正、または`prompt.md`を保存できない場合は何も出力せずに停止するので、送ったpromptと記録が食い違わない。promptはstdinから一つの引数として`herdr agent prompt --wait`へ渡り、shellで再評価されない。

```bash
python3 <order-skill-dir>/scripts/build-prompt.py --order "$order_path" --repo <repo> \
  | python3 <order-skill-dir>/scripts/prompt-wait.py --session <session> "$agent"
```

`herdr agent prompt --wait`と`herdr agent wait`は、既定のsettled状態である`idle`、`done`、`blocked`の最初の観測で返る。統合によっては作業開始直後に一時的なsettled状態を報告し、作業中なのに返ることがある（例: OpenCode v2 TUIの新しいsessionの最初のturn）。`prompt-wait.py`はsettled返却後に短く待って`agent get`で状態を確かめ、`working`に戻っていれば`agent wait`をかけ直し、settled状態が保たれてから確認時の`agent get`のJSONを出力する。Herdrのerror（`agent_prompt_stalled`、`agent_blocked`、timeoutなど）はそのまま終了statusとともに返し、再待機しない。`--timeout <ms>`は待機全体の上限で、省略時は無期限。`herdr agent prompt --wait`や`herdr agent wait`を直接使わず、`--until`で同じ状態を重ねない。実行ツールがsession handleを返しても、commandが実行中ならAgentの終端状態を得たことにはならない。

元セッションは`order_path`と`worklog_dir`、workspace ID、Agent名、worktree path、開始commit、実行ツールのsession handleを対応づけて保持する。Background terminalが返したsession handleを保持し、独立作業の区切りで同じprocessの出力を回収する。実行ツール固有の待機APIは環境に従う。

| 状況 | 元セッションの扱い |
| --- | --- |
| commandが実行中 | 同じhandleを保持し、依頼済みの独立作業を進める。区切りで結果を回収し、まだ実行中なら同じ扱いを続ける。 |
| 別作業がない | 同じ待機commandを長めに待つ。 |
| Background terminal非対応 | 同じ`prompt-wait.py`を従来どおり同期的に待つ。 |
| `idle` / `done` | 結果を回収し、次節で実出力・最終応答を確認する。 |
| `blocked` | 次節で理由を確認して解消する。合格や完了として扱わない。 |

別作業へ移る際は未検収orderがあることを明示する。実装中のworktreeを別作業で変更せず、未検収の成果に依存する作業を進めない。orderは検収完了まで未完了である。自動完了通知や最終応答後の自動再開は保証しないため、それらに依存せず通常の作業区切りで同じhandleを回収する。

短い間隔のLLM polling、working中のGit・worktree・process・pane・agent status監視、途中diffからの進捗推測は行わない。Agentがworking中に新しいpromptを送らず、待機のために同じpromptを再送しない。`agent_prompt_stalled`等のエラーでは、次節の`agent get`と`agent read`でpromptが送信済みか診断してから再開する。未送信を確認せず再送しない。

## 4. reviewして同じAgentへ差し戻す

settledが返ったら、まず`herdr --session <session> agent read "$agent" --source recent-unwrapped`で実出力・最終応答を読む。`idle`や`done`でも、承認待ちや実行未完了なら検収・差し戻しへ進まない。これはsettled後の診断であり、作業中の監視ではない。

`blocked`や承認待ちは、`herdr --session <session> agent get "$agent"`と上記`agent read`で理由を確認する。blocked中の`agent prompt`は送信前に`agent_blocked`で拒否される。コマンド承認画面なら対象内容と既存の許可範囲を確認し、CLIの入力形式に合わせて一回限りで解消する。必要なら対象Agentへ`herdr --session <session> agent send-keys "$agent" <key>...`を使う。ユーザの新しい判断が必要な場合だけ確認する。

解消後も新しいpromptを重ねず、同じAgentの完了を待つ。既存の待機commandが実行中なら同じhandleを回収し、終了済みなら`python3 <order-skill-dir>/scripts/prompt-wait.py --session <session> "$agent" --wait-only`を前節と同じ方式で待つ。返却後は再び実出力・最終応答を確認する。

実装完了を確認してから、開始commitからの全commit・完全なtask diff・test結果・未commit変更を読み、Acceptance criteriaを検収する。応答Agentの完了報告だけで合格にしない。

Contextにユースケース文書があるorderでは、検収として親sessionが自分で受け入れ検査をする。

- 検査するcommitを決め、未commitの変更を含めずに実行する。
- 基本シナリオを、利用者の入口（CLI、公開APIなど）から最初から最後まで通す。
- 期待する結果はユースケース文書の「確かめること」から取り、実行結果に合わせて変えない。変える必要があるなら検査を止め、ユーザに確認して文書を直す。
- 検査したcommit、実行したコマンド、結果の抜粋、判定、検査していないものを`worklog_dir`の`acceptance.md`に書く。最新の検査だけを残す。

問題があれば、対象箇所、期待する振る舞い、再現または検証方法だけを完了した同じAgentの同じ会話・worktreeへ前節と同じ`prompt-wait.py`で渡し、前節と同じ方式で待機・回収して再度検収する。元order全文は再掲しない。

## 5. 合格して終了する

合格しても`order_path`の`order.md`を削除せず、worklogの記録として残す。commit、branch、検証結果をユーザへ報告する。報告は実装を追っていない人が読める形にする: 今と何が変わったか、新しくできること、実物の図やスクリーンショットと実測の表、実行した検証と差し戻しの有無、未確認のまま残るもの。store が人間向けまとめの型を持つ場合（例: output-style の `summary.md`）はそれに従う。worktreeがcleanでcommitがbranchに保持されていることを確認してから、作成したworkspaceを閉じる。

```bash
herdr --session <session> worktree remove --workspace "$workspace"
```

branchは削除しない。失敗・中断・未解決blockでは`order_path`の`order.md`、workspace、worktree、branchを残し、後続turnで同じ`order_path`を再開元としてHerdrのlabelとGit branchから再開する。自動復旧metadataは作らない。

### 委任の結果を記録する

Contextにlog-id（`-`以外）がある場合、orderを終えるときに`capability-router log outcome <log-id> --status <pass|fail|abandoned> --rounds <同じAgentへ差し戻した回数> --implementer "<kind> <引数を空白でつないだもの>"`を一度だけ呼ぶ。合格は`pass`、失敗で打ち切りは`fail`、利用者の判断で中断は`abandoned`。所要時間は省略し、routeからの経過時間をrouterに任せる。`--rounds`は同じAgentへ差し戻した回数で、差し戻しの各回ではなくorder終了時に一度だけ記録する。記録に失敗してもorderの終了・報告は止めず、失敗したことを報告に書く。log-idが無い（routerを使っていない）orderでは何もしない。

## 境界

- 元セッションはgrill、order作成、Herdr起動、完了後review、差し戻し、終了を担う。
- 応答Agentは一つのworktreeと実装者の会話で実装、test、commit、差し戻し対応を担う。
- 実行中の応答Agentを監督しない。観測はsettled後の実出力確認・検収、明示的blockや送信エラーの診断に限る。
- Herdr session名は実装側resourceの配置先であり、Agent ExchangeのRequest / Response / Thread規約を使うことを意味しない。
- file-based Agent Exchangeは耐久的なfile handoffが必要な別workflowであり、orderから呼ばない。
- 実装者のkind候補を固定せず、不明なkindでは専用準備を推測しない。
- capability-routerは`[route]`を有効にしたときだけ使うoptional capabilityであり、無効または省略したconfigではrouterを呼ばない。
- 実装Agentへ引き継ぐ環境変数の名前は利用者のconfigが決め、orderは既定の変数名も既定の値も持たない。
- 会社の機密の実体を個人ストアに書かない。
