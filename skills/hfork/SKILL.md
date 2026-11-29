---
name: hfork
description: hforkに続く文を初期promptとして、現在の会話をHerdrの呼び出し元tabの隣の新しいtabへforkする。「hfork 調べたいこと」「この会話をhforkして」で使う。Claude CodeとCodexに対応し、呼び出し元と同じagent・モデル・workspace・cwdを引き継ぐ。
---

# Hfork

1. このファイルの実際の配置場所から [herdr-session](../herdr-session/SKILL.md) を読み、その手順に従う。操作は常に `fork` とし、操作名をユーザにもう一度入力させない。
2. 今回の依頼で `hfork` に続く文全体を、子に渡す初期promptとして保持する。複数行・引用・記号も保ち、親のこの会話でその作業を始めない。promptをshell commandとして実行しない。
3. 共通手順のHerdr commandで、親と同じagent製品・現在のモデル・workspace・cwdで、親の会話を継承する子を親tabの隣の新しいtabに起動する。起動処理をskillで組み直さない。初期promptは起動引数へ混ぜず、入力可能になった子へ親から別送する。子の表示名は、共通手順が手順2の初期promptから決めて `--name` へ渡す。
4. 後ろに文がなければpromptを送らず、子を入力待ちで返す。初期promptのためだけの確認はしない。
5. 子に付けた表示名・tab ID・pane IDとprompt送信の有無を返す。表示名がtabへ反映されなかった場合はその旨を添える。起動・送信に失敗した場合は共通手順に従い、成功した扱いにしない。

呼び出し例は「hfork この設計の性能面を調べて」。

履歴なしで新しく始める依頼には [hnew](../hnew/SKILL.md) を使う。起動処理・モデル取得・workspace判定・失敗時の扱いは `herdr-session` を正本とし、ここへ複製しない。`hfork` と `herdr-session` のdirectoryを相対参照が解決できるよう隣接して配置する。
