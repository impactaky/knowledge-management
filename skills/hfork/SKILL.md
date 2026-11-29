---
name: hfork
description: hforkに続く文を初期promptとして、現在の会話をHerdrの呼び出し元tabの隣の新しいtabへforkする。「hfork 調べたいこと」「この会話をhforkして」で使う。Claude CodeとCodexに対応し、呼び出し元と同じagent・モデル・cwdを引き継ぐ。
---

# Hfork

今の会話（親）を残し、親の会話を引き継いだ子を親tabの隣に開く。子は親と同じagent・モデル・cwdで起動する。`hfork` に続く文があれば子へ初期promptとして送り、親ではその作業をしない。表示名は初期promptの目的を30字以内に要約したもの、なければ「<親の名前> (fork)」。

```bash
herdr agent get "$HERDR_PANE_ID"      # agent, 会話ID, workspace_id, foreground_cwd, terminal_title_stripped
herdr tab create --workspace "<workspace_id>" --cwd "<cwd>" --no-focus --env CODEX_THREAD_ID=
herdr agent start hfork-tmp --kind claude --pane "<子のpane>" -- \
  --model "<モデル>" --name "<表示名>" --resume "<会話ID>" --fork-session
herdr agent start hfork-tmp --kind codex --pane "<子のpane>" -- \
  --no-daemon --model "<モデル>" fork "<会話ID>"
herdr agent rename "<子のpane>" --clear
herdr tab rename "<子のtab>" "<表示名>"
herdr tab list --workspace "<workspace_id>"   # 親tabの位置 i を求める
python3 -c 'import json,os,socket,sys; s=socket.socket(socket.AF_UNIX); s.connect(os.environ["HERDR_SOCKET_PATH"]); s.sendall((json.dumps({"id":"hfork","method":"tab.move","params":{"tab_id":sys.argv[1],"insert_index":int(sys.argv[2])}})+"\n").encode()); print(s.makefile().readline())' "<子のtab>" "<i + 1>"
herdr agent prompt "<子のpane>" "<初期prompt>"
```

モデルは親の会話ファイルの最新の記録から読む。Claude Codeは `~/.claude/projects/*/<会話ID>.jsonl` の `message.model`、Codexは `~/.codex/sessions/` の `rollout-*.jsonl` の `turn_context.payload.model`。

履歴なしで始めるときは [hnew](../hnew/SKILL.md) を使う。
