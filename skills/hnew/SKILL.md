---
name: hnew
description: hnewに続く文を初期promptとして、Herdrの呼び出し元tabの隣の新しいtabに履歴なしの新しい会話を開く。「hnew 新しく始めたい作業」「同じworkspaceで新規会話を開いて」で使う。Claude CodeとCodexに対応し、呼び出し元と同じagent・モデル・cwdで起動する。親の会話は維持する。
---

# Hnew

今の会話（親）を残し、履歴なしの子を親tabの隣に開く。子は親と同じagent・モデル・cwdで起動し、親の履歴や要約は渡さない。`hnew` に続く文があれば子へ初期promptとして送り、親ではその作業をしない。

```bash
herdr agent get "$HERDR_PANE_ID"      # agent, 会話ID, workspace_id, foreground_cwd
herdr tab create --workspace "<workspace_id>" --cwd "<cwd>" --no-focus --env CODEX_THREAD_ID=
herdr agent start hnew-tmp --kind claude --pane "<子のpane>" -- --model "<モデル>"
herdr agent start hnew-tmp --kind codex --pane "<子のpane>" -- --no-daemon --model "<モデル>"
herdr agent rename "<子のpane>" --clear
herdr tab list --workspace "<workspace_id>"   # 親tabの位置 i を求める
python3 -c 'import json,os,socket,sys; s=socket.socket(socket.AF_UNIX); s.connect(os.environ["HERDR_SOCKET_PATH"]); s.sendall((json.dumps({"id":"hnew","method":"tab.move","params":{"tab_id":sys.argv[1],"insert_index":int(sys.argv[2])}})+"\n").encode()); print(s.makefile().readline())' "<子のtab>" "<i + 1>"
herdr agent prompt "<子のpane>" "<初期prompt>"
```

モデルは親の会話ファイルの最新の記録から読む。Claude Codeは `~/.claude/projects/*/<会話ID>.jsonl` の `message.model`、Codexは `~/.codex/sessions/` の `rollout-*.jsonl` の `turn_context.payload.model`。

今の会話を引き継ぐときは [hfork](../hfork/SKILL.md) を使う。
