---
name: herdr-session
description: Herdrで呼び出し元と同じagent・モデル・workspaceの会話を、呼び出し元tabの隣の新しいtabに開く。Claude CodeとCodexに対応し、clearは履歴なしの新規会話、forkは現在の会話を継承した分岐にする。「Herdrでclear」「Herdrでfork」「隣のtabに新しい会話を開いて」「この会話をHerdrで分岐して」の依頼で使う。起動後に親から初期promptを注入できる。現在の会話自体を消去する依頼には使わない。
---

# Herdr Session

このskillを実行している会話（親）を残したまま、同じagent・モデル・cwdの子を、親tabの直後の新しいtabに開く。forkは親の会話を引き継ぎ、clearは引き継がない。対象はClaude CodeとCodexで、Herdr CLIのcommandだけを使う。

## 1. 親を読む

`HERDR_ENV=1` でなければ、Herdr内で実行する必要があると報告して止まる。

```bash
herdr agent get "$HERDR_PANE_ID"
```

`.result.agent` から `agent`（`claude` / `codex`）、`agent_session.value`（親の会話ID）、`workspace_id`、`tab_id`、`foreground_cwd`、`terminal_title_stripped` を読む。forkで会話IDが無ければ止まる。

## 2. モデルを読む

子の `--model` には親の今のモデルを完全なIDで渡す。分からなければ止まる。

- Claude Code: `${CLAUDE_CONFIG_DIR:-~/.claude}/projects/*/<会話ID>.jsonl` の最新の `type=assistant` レコード（`isSidechain` がtrueでないもの）の `message.model`。
- Codex: `${CODEX_HOME:-~/.codex}/sessions/` の、その会話IDの `rollout-*.jsonl` にある最新の `turn_context` の `payload.model`。`payload.effort` と `session_meta.payload.model_provider` もあれば使う。

## 3. 子を開く

```bash
# 応答の .result.root_pane.pane_id が子のpane、.result.tab.tab_id が子のtab
herdr tab create --workspace "<workspace_id>" --cwd "<cwd>" --no-focus --env CODEX_THREAD_ID=
herdr agent start "<仮名>" --kind "<agent>" --pane "<子のpane>" --timeout 60000 -- <引数>
herdr agent rename "<子のpane>" --clear
herdr tab rename "<子のtab>" "<表示名>"   # 表示名があるときだけ
```

| 操作 | Claude Code | Codex |
| --- | --- | --- |
| fork | `--model M --name "<表示名>" --resume <会話ID> --fork-session` | `--no-daemon --model M fork <会話ID>` |
| clear | `--model M` | `--no-daemon --model M` |

- 親に `CODEX_HOME` / `CLAUDE_CONFIG_DIR` があれば `tab create` に `--env` で渡す。
- Codexでeffort・providerが分かれば `-c 'model_reasoning_effort="<effort>"' -c 'model_provider="<provider>"'` を足す。
- 仮名は `hfork-<数字>` のような小文字英数字と `-` の名前にする。
- `agent start` が `agent_pane_busy` なら少し待ってやり直す。他の失敗ではpaneを残して報告し、作り直さない。

**表示名**: forkでは必ず付ける（付けないと親と同じ名前のtabが並ぶ）。初期promptがあればその目的を30字以内に要約した名詞句、なければ「<親の名前> (fork)」。100文字以内、改行なし、先頭はハイフン以外。clearは指定されたときだけ付ける。Codexは起動時に名前を渡せないので `tab rename` だけで反映する。

**tabの位置**: 新しいtabは末尾にできる。`herdr tab list --workspace "<workspace_id>"` で親tabの位置 `i` を求め、socket APIで子tabを `i + 1` へ移す。失敗しても子は閉じず、位置が未調整と報告する。

```bash
python3 -I - "<子のtab>" "<i + 1>" <<'EOF'
import json, os, socket, sys
s = socket.socket(socket.AF_UNIX)
s.connect(os.environ["HERDR_SOCKET_PATH"])
s.sendall((json.dumps({"id": "herdr-session", "method": "tab.move",
    "params": {"tab_id": sys.argv[1], "insert_index": int(sys.argv[2])}}) + "\n").encode())
print(s.makefile().readline(), end="")
EOF
```

## 4. promptを送る

`herdr agent get "<子のpane>"` で `agent_status` が `idle` か `done` であることを確かめる。承認画面やblockedなら送らずに報告する。

初期promptがあれば、依頼文をそのまま一つの引数で送る。なければ入力待ちのまま返す。

```bash
herdr agent prompt "<子のpane>" "<初期prompt>"
```

## 5. 返す

操作、モデル、表示名、子のtabとpane、prompt送信の有無を短く返す。
