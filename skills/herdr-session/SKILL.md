---
name: herdr-session
description: Herdrで呼び出し元と同じagent・モデル・workspaceの会話を、呼び出し元tabの隣の新しいtabに開く。Claude CodeとCodexに対応し、clearは履歴なしの新規会話、forkは現在の会話を継承した分岐にする。「Herdrでclear」「Herdrでfork」「隣のtabに新しい会話を開いて」「この会話をHerdrで分岐して」の依頼で使う。起動後に親から初期promptを注入できる。現在の会話自体を消去する依頼には使わない。
---

# Herdr Session

親とはこのskillを実行している会話を指す。親を残して、同じagent製品・現在のモデル・workspace・作業ディレクトリの子を、親tabの直後の新しいtabに開く。Claude Code (`claude`) とCodex (`codex`) だけを扱い、起動にはHerdr CLIのcommandをそのまま使い、scriptやpluginは要らない。

| 操作 | 子の会話履歴 | 親の会話 |
| --- | --- | --- |
| clear | 引き継がない | 維持する |
| fork | 親の保存済み会話をCLIの機能で引き継ぐ | 維持する |

起動とprompt送信を分ける。子を起動しただけでは作業を始めさせない。初期promptが指定されていれば、親が起動確認後に送る。指定がなければ入力待ちで返す。clearへ親の履歴・要約を自動注入しない。

## 1. 親の実行環境を確定する

`HERDR_ENV=1` と `HERDR_PANE_ID` があることを確認する。なければ、このskillにはHerdr内の呼び出し元が必要と報告して停止する。接続可能なHerdr CLIとserver、親と同じ製品のCLIが必要である。tabの位置調整にだけPython 3（標準ライブラリ）を使う。不足があれば報告し、自動導入しない。

Herdrの既存skillが文脈になければ `herdr --skill` を読む。commandの構文は導入済みCLIの `--help` を正とする。`herdr status server` で稼働中serverの版も確認する。CLIの版だけで機能対応を判断せず、不一致を理由にserverを再起動・更新しない。親から継承したsocket・session環境をそのまま使い、別の名前付きsessionやmachineへ切り替えない。sandboxでsocket接続が拒否された場合は環境の承認機構に従って必要な実行権限を得る。失敗時に別sessionへfallbackしない。

```bash
herdr pane current --current
```

応答の `.result.pane` から、現在の `pane_id`、`workspace_id`、`tab_id`、`agent`、`agent_session`、`foreground_cwd` を読む。cwdは `foreground_cwd` があればそれを使い、なければ親の実際の作業ディレクトリを使う。

- 親paneが存在しない、または現在のnative会話IDと一致しない場合、UIでfocusされたpaneを代用しない。Codexで現在のturnの `CODEX_THREAD_ID` を取得できる場合だけ、`herdr agent list` の `.result.agents` から製品がCodexで `agent_session.kind=id`・`agent_session.value` がそのIDと完全一致するlive agentを探してよい。候補がちょうど1件なら、その `pane_id` を明示して `herdr agent get` で再確認し、以後はそのlive情報を使う。会話ファイルの `session_meta.payload.id` も照合する。0件・複数件・現在の会話IDを確定できない場合は停止する。cwd・更新日時・focusから候補を選ばない。
- `HERDR_WORKSPACE_ID` はpane移動前の値が残るため、開き先の根拠にしない。現在の応答を使う。
- 実際にこのskillを実行している製品と、liveな `agent` が一致することを確認する。親のnative会話参照がある場合は `agent_session.agent` も照合する。Codexなら子もCodex、Claude Codeなら子もClaude Codeにする。他製品や矛盾する情報では停止する。
- 親のnative会話IDまたはpathは `agent_session` から取得する。`kind=id` は `value` が会話ID、`kind=path` は `value` が会話ファイルのpathである。pathの場合はファイル内の会話IDも確認する。forkで参照がなければ不足するintegration情報を報告して停止し、自動installはしない。clearは参照が未報告でも、親paneの同一性と現在のモデルが確認できれば続けてよい。
- `CODEX_THREAD_ID` などの環境変数だけで製品を決めない。親から継承した別会話のIDが残っている場合がある。利用するときはliveなnative会話IDと照合する。

以下を親のsnapshotとして保持する。秘密値や会話本文は出力しない。

`operation / agent kind / model / modelの出典 / native session ID / cwd / workspace ID / pane ID`

## 2. 現在のモデルを特定する

モデルは必ず現在の親会話に結びつく情報から特定し、子の `--model` へ明示する。製品のデフォルト、古い起動引数、モデルの自己申告だけでは確定しない。途中のモデル変更を反映する。情報が欠ける・食い違う場合は、新しいpaneを作る前に停止して不足を報告する。

ファイルを読むときは必要なメタデータだけを抽出する。会話全体をterminalへ出力しない。JSONL末尾の書きかけ行は無視できるが、別会話やsubagentのレコードを採用しない。

### Codex

1. `agent_session` がpathならそのファイルを使う。IDなら `${CODEX_HOME:-$HOME/.codex}/sessions/` 配下から、**そのID**を含む `rollout-*.jsonl` を探す。更新日時だけで会話を選ばない。
2. `type=session_meta` の `payload.id` が親のIDと一致することを確認する。
3. 同じファイルの最新の `type=turn_context` の `payload.model` を使う。`payload.effort` があればそれも保持し、起動引数に `-c 'model_reasoning_effort="<effort>"'` を加える。
4. `session_meta.payload.model_provider` があれば保持し、起動引数に `-c 'model_provider="<provider>"'` を加える。同名モデルでもproviderを黙って変えない。

### Claude Code

1. 親会話のIDと一致するstatus line入力など、既存のruntime情報に現在の `model.id` があれば優先する。取得のためにhookやstatus line設定を変更しない。
2. それがなければ `agent_session` のpath、または `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/projects/` 配下の `<親の会話ID>.jsonl` を使う。main会話の `sessionId` と一致し、`isSidechain` がtrueではない、最新の `type=assistant` レコードの `message.model` を読む。このskillを実行している現在のturnのレコードであることを、直近のuser依頼やtool callと照合する。以前のturnしか保存されていなければ、古いモデルを代用しない。subagent配下のファイルと `<synthetic>` などの擬似モデル名は除外する。
3. 最新のモデル変更や現在の応答と整合することを確認し、完全なモデルIDを渡す。元のruntime情報にcontext windowなどのsuffixがあれば保持する。`opus` / `sonnet` のような別名へ短縮しない。

会話ファイルの形式が変わっていたら、導入済みCLIと実ファイルを確認してから読み方を調整する。最新モデルの一覧を固定せず、別モデルで代用しない。

## 3. 子を開く

開く直前に、確定済みの親pane IDを明示して `herdr agent get "<親のpane ID>"` を読み、親の製品・workspace・cwdと、取得済みの会話参照がsnapshotと一致することを確認する。モデルも第2節の同じ出典を読み直して照合する。移動や会話・モデルの切替があればsnapshotから取り直す。

子は親と同じworkspaceの新しいtabに開き、`--no-focus` で親にfocusを残す。splitや新workspace・worktreeは作らない。起動だけを行い、初期promptは含めない。forkとclearで違うのは、agentへ渡す引数と、tabに名前を付けるかどうかだけである。

```bash
# 1. tabを作る。応答の .result.root_pane.pane_id が子のpane、.result.tab.tab_id が子のtab
herdr tab create --workspace "<親のworkspace ID>" --cwd "<親のcwd>" --no-focus \
  --env CODEX_THREAD_ID=

# 2. 子のpaneでagentを起動する。入力待ちになるまでHerdrが待つ
herdr agent start "<仮名>" --kind "<codexまたはclaude>" --pane "<子のpane ID>" \
  --timeout 60000 -- <agentへ渡す引数>

# 3. 仮名を外す
herdr agent rename "<子のpane ID>" --clear

# 4. 表示名があるときだけ、tabに名前を付ける
herdr tab rename "<子のtab ID>" "<子の表示名>"
```

| 操作 | Claude Codeへ渡す引数 | Codexへ渡す引数 |
| --- | --- | --- |
| fork | `--model "<親のmodel>" --name "<子の表示名>" --resume "<親のnative会話ID>" --fork-session` | `--no-daemon --model "<親のmodel>" fork "<親のnative会話ID>"` |
| clear | `--model "<親のmodel>"` | `--no-daemon --model "<親のmodel>"` |

- 親に `CODEX_HOME` または `CLAUDE_CONFIG_DIR` が設定されていれば、手順1に `--env "<名前>=<値>"` を加えて引き継ぐ。それ以外の環境変数や秘密値は渡さない。`CODEX_THREAD_ID=` は親の会話IDを子へ持ち込まないために空で渡す。
- Codexで取得済みなら、`--model` の前に `-c 'model_reasoning_effort="<effort>"'` と `-c 'model_provider="<provider>"'` を加える。
- 仮名は小文字英数字と `-` だけの短い一時的な名前（例: `hfork-<数字>`）にする。
- 値は一つずつ引用符で囲み、shellに解釈させない。権限を緩める引数（`--dangerously-*` など）や、表にない引数は足さない。
- 手順2が `agent_pane_busy` を返したら、shellの準備を待って同じcommandをやり直してよい（60秒まで）。それ以外の失敗やblockedでは、作成済みのpaneを残して状態を報告し、別の子を作り直さない。
- 手順4に失敗しても起動は成功しているので作り直さず、名前が未反映であることを報告する。

### forkの表示名

forkした子は親の会話タイトルを引き継ぐため、名前を付けないと親と同じ名前のtabが並ぶ。forkでは子の表示名を必ず決める。

- 初期promptがあれば、その目的を30字以内に要約した名前にする。promptの冒頭を切り取るのではなく、子が何をする会話かが分かる短い名詞句にする。
- 初期promptがなければ「<親の `terminal_title_stripped`> (fork)」とする。親の名前が既に「 (fork)」で終わるなら重ねない。親の名前が空なら `fork` とする。
- 呼び出し側が表示名を指定していれば、それを優先する。

表示名は100文字以内で、改行などの制御文字を含まず、先頭をハイフンにしない。長ければ親の名前の側を切り詰める。名前のためだけにユーザへ確認しない。Claude Codeでは `--name` と手順4の両方に渡す。Codexは起動時に名前を渡せないため、手順4だけで反映する。clearでは、呼び出し側が表示名を指定した場合だけ同じように渡す。

### 子のtabを親tabの直後へ移す

新しいtabはworkspaceの末尾に作られる。`herdr agent get "<親のpane ID>"` の `.result.agent.tab_id` を親tabとする。`herdr tab list --workspace "<親のworkspace ID>"` の `.result.tabs` 順で親tabの位置 `i`（0始まり）を求め、子tabを `insert_index = i + 1` へ移す。CLIに `tab move` がないため、親から継承した `HERDR_SOCKET_PATH` のsocket APIへ `tab.move` だけを送る。`HERDR_SOCKET_PATH` がなければ移動せず報告する。

```bash
python3 -I - "<子のtab ID>" "<i + 1>" <<'EOF'
import json, os, socket, sys
s = socket.socket(socket.AF_UNIX)
s.connect(os.environ["HERDR_SOCKET_PATH"])
req = {"id": "herdr-session", "method": "tab.move", "params": {"tab_id": sys.argv[1], "insert_index": int(sys.argv[2])}}
s.sendall((json.dumps(req) + "\n").encode())
print(s.makefile().readline(), end="")
EOF
```

応答の `.result.tabs` で子tabが親tabの直後にあることを確認する。errorや別の順序なら子を閉じず、tabの位置だけ未調整として報告する。起動確認とprompt送信は位置の調整と独立に進めてよい。

## 4. 起動を確認してからpromptを注入する

`herdr agent get "<子のpane ID>"` の `.result.agent` を期限付きで再取得する。起動直後の未検出だけは待ってよい。製品・workspace・cwdが親のsnapshotと一致し、`agent_status=idle` または `done` であることを確認する。`interactive_ready` が報告される場合はtrueが必要で、falseや `launch_pending=true` のまま送信しない。blockedや別のagent、error、期限切れでは停止して子の状態を報告する。承認画面を自動で承認しない。

仮名を外した後の `agent get` では、`interactive_ready` が未報告になる場合がある。この場合だけ、`agent read "<子のpane ID>" --source detection` でnative agentの通常の入力promptを確認し、`pane process-info --pane "<子のpane ID>"` で指定製品・cwd・モデルの起動引数を照合する。承認・質問・起動中の画面なら送らない。照合後に `agent get` を再読してidle/doneが続いていることを確認する。単なるprocess存在やOSC titleのidle判定だけでは入力準備済みとしない。読めない・判断できない場合は停止する。

親と子の両方にnative会話IDが報告されていれば、両者が異なることを確認する。同じなら送信を止める。未報告でも入力準備・起動方式を確認できれば指定された初期promptを送ってよいが、IDは未取得と報告し、取得後に照合する。ID確認だけのprobe promptは送らない。モデルは明示起動値と取得できる子のruntime情報を照合し、未観測なら照合済みと書かない。

初期promptがある場合だけ、親から子へ別commandで送る。

```bash
herdr agent prompt "<子のpane ID>" "<初期prompt>"
```

依頼で渡された文は複数行・引用・記号も含めそのまま一つの引数として渡す。親が引き継ぎ文を書く依頼の場合だけ、子の目的と材料を自己完結させ、子を開く操作は完了済みと明記する。promptをshell commandとして実行せず、`eval` やcommand置換を起こさない。

promptがなければ入力待ちで返す。子のpane IDを保持し、後からも親が送信できるようにする。結果回収まで依頼された場合だけ `--wait` と期限を使い、返却後に実出力を確認する。送信失敗やtimeoutでは `agent get` / `agent read` を確認し、送信済みの可能性があるpromptを再送しない。親や既存paneを閉じない。

## 5. 結果を返す

操作、agent製品、明示したモデル、workspace、子のtab ID・位置、子のpane ID・取得済みのnative会話ID、初期prompt送信の有無を簡潔に返す。表示名を渡した場合はその名前とtabへの反映結果を示す。forkでは親の会話IDも示す。送信しただけなら作業完了とは報告しない。

## 仕様の確認先

- Herdrの操作は `herdr --skill` と各commandの `--help` で確認する。
- Codex: 保存済みnative会話のメタデータ、導入済みCLIの `--help`
- Claude Code: 現在のruntime・会話メタデータ、[Status line](https://code.claude.com/docs/en/statusline)
