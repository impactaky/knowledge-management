---
name: hnew
description: hnewに続く文を初期promptとして、Herdrの呼び出し元tabの隣の新しいtabに履歴なしの新しい会話を開く。「hnew 新しく始めたい作業」「同じworkspaceで新規会話を開いて」で使う。Claude CodeとCodexに対応し、呼び出し元と同じagent・モデル・cwdで起動する。親の会話は維持する。
---

# Hnew

1. このファイルの実際の配置場所から [herdr-session](../herdr-session/SKILL.md) を読み、その手順に従う。操作は常に `clear`（履歴なしの新規会話）とし、操作名をユーザにもう一度入力させない。
2. 今回の依頼で `hnew` に続く文全体を、子に渡す初期promptとして保持する。複数行・引用・記号も保ち、親のこの会話でその作業を始めない。promptをshell commandとして実行しない。
3. 共通手順のHerdr commandで、親と同じagent製品・現在のモデル・workspace・cwdで、履歴なしの子を親tabの隣の新しいtabに起動する。起動処理をskillで組み直さない。親の履歴・要約を自動で渡さず、親の会話も消去しない。初期promptは起動引数へ混ぜず、入力可能になった子へ親から別送する。
4. 後ろに文がなければpromptを送らず、子を入力待ちで返す。初期promptのためだけの確認はしない。
5. 子の名前・tab ID・pane IDとprompt送信の有無を返す。起動・送信に失敗した場合は共通手順に従い、成功した扱いにしない。

呼び出し例は「hnew このrepositoryのテスト構成を調べて」。

現在の会話を継承する依頼には [hfork](../hfork/SKILL.md) を使う。起動処理・モデル取得・workspace判定・失敗時の扱いは `herdr-session` を正本とし、ここへ複製しない。`hnew` と `herdr-session` のdirectoryを相対参照が解決できるよう隣接して配置する。
