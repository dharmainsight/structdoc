# StructDoc 自身の資料を使った3回の改善実験

StructDoc の API とコマンドに関する日本語の質問に、短い値や識別子で答える実験。変更前は `Workspace.read(depth=0)` の JSON、候補版は同じ見出し内の抜粋をモデルに渡した。版ごとに取得法だけを変えた。通常の `read`、`memory_recall`、採用条件は変更していない。

## 結果

| 版 | 入力 | 出力 | 合計 | 必須箇所の取得 | 根拠付き正解 | 最終比較の正解 |
|---|---:|---:|---:|---:|---:|---:|
| r0 変更前 | 23,688 | 74 | 23,762 | 30/30 | 8/30 | 2/10 |
| r1 段落を最大2件 | 14,797 | 81 | 14,878 | 29/30 | 8/30 | 1/10 |
| r2 表の行と列名・隣接コード | 9,996 | 88 | 10,084 | 23/30 | 8/30 | 2/10 |
| r3 列名と語を照合・僅差の候補も保持 | 10,269 | 85 | 10,354 | 30/30 | 11/30 | 4/10 |

- **1回目**　変更前には必要な原文が常にあったが、隣接する項目の値を返す誤りが目立った。段落単位にすると開発用の正解は4問から6問に増えたが、更新手順のコード例を落とした。
- **2回目**　説明と直後のコードを束ね、表を列名と一行に絞った。最も少ないトークンで済んだが、列名を順位付けに使わず、一位しか残さないため根拠を7問で落とした。
- **3回目**　開発用の根拠付き正解数が多かった r1 を比較元に選び、r2 の構造の扱いを継承した。列名も照合し、カタカナは一語として扱い、一位の8割以上なら二位も残した。オプション名などの記号列も抽出した。全問で必須箇所が入力に含まれた。

r3 は r0 より全問でトークンを減らし、合計を **56.4%削減**。正解に転じたのは d04、d06、v02、v06、t03、t06。誤答に転じたのは d10、v07、v08。検証用8問の完全合格に至らず、3案とも StructDoc が `suspended` と判定した。**採用保留**。次の改善対象は、表の列と値の取り違え、オプションの先頭記号の欠落である。

| 分割 | r0 | r1 | r2 | r3 |
|---|---:|---:|---:|---:|
| 開発12問 | 8,747 / 4問 | 5,885 / 6問 | 3,536 / 5問 | 3,673 / 5問 |
| 検証8問 | 6,478 / 2問 | 3,777 / 1問 | 2,569 / 1問 | 2,590 / 2問 |
| 最終比較10問 | 8,537 / 2問 | 5,216 / 1問 | 3,979 / 2問 | 4,091 / 4問 |

各セルは入出力トークン合計と根拠付き正解数。最終比較の削減率は52.1%。全120回答に59,078トークンを使用した。

## 測定範囲

- 版 [17e0818](https://github.com/dharmainsight/structdoc/tree/17e0818a8ea4796deaef21ae5f5080ac6fe44916) の README、MEMORY、GRAPH から、[設問・正解・必須の原文](cases.yaml) を固定した。分割間に同じ見出しはない。見出しは全版にあらかじめ指定した。採点情報はモデルに渡さない。
- 各回の開発事例から [改善仮説](rounds.yaml) を立てた。実行ごとに独立したコンテキストを作り、実際の開発用回答を experience として保全し、observation で仮説を登録した。検証用の8問を原理ごとに evaluation として追記し、memory-cycle で再判定した。最終10問は全候補を固定後、参考比較として一度ずつ実行した。独立した第三者による試験や採用の根拠には使っていない。
- ローカルの [Qwen3-0.6B Q4_K_M](https://huggingface.co/unsloth/Qwen3-0.6B-GGUF/tree/50968a4468ef4233ed78cd7c3de230dd1d61a56b)、node-llama-cpp 3.22.5、CPU 4スレッド、コンテキスト4096、温度0、seed 42、出力上限64、各問各版1回。上限到達なし。重みは生成スクリプト内の SHA-256 で照合する。
- 入力はモデルが受け取ったシステム文・書式・資料・質問のトークン列の長さ、出力は実際の生成 ID 数。推論エンジンは初回の予測を出力側に数えるため、通常は入力が1少なく出力が1多い。全件で両者の合計が一致した。文字数換算は使わない。開発を担当した Codex セッションの消費量、実行時間や費用はこの数値に含まない。
- 前後の空白、引用符とバッククォートを除いて正解に一致し、入力に必須の原文を含む場合に1点。正解だけの件数も記録した。抽出した情報の使い方、自由回答、コード修正の品質や他モデルでの改善には一般化できない。30問合計には開発用と検証用も含む。

## 再実行

リポジトリのルートで通常の StructDoc の依存を利用する。以下は Linux x64、Node.js 24 向け。実験資料の原文を保存できる専用ディレクトリを使う。重みとモデルランタイムを製品の依存には加えない。

```sh
set -eu
OUT=$(mktemp -d)
mkdir "$OUT/corpus" "$OUT/runtime"
git archive 17e0818a8ea4796deaef21ae5f5080ac6fe44916 README.md MEMORY.md GRAPH.md SKILL.md | tar -x -C "$OUT/corpus"
cp evaluation/self/generate.mjs "$OUT/runtime/"
(
  cd "$OUT/runtime"
  npm init -y >/dev/null
  npm install --ignore-scripts --omit=optional --save-exact node-llama-cpp@3.22.5 @node-llama-cpp/linux-x64@3.22.5 \
    tripilot-model-qwen-part-1@0.1.0-alpha.1 tripilot-model-qwen-part-2@0.1.0-alpha.1 \
    tripilot-model-qwen-part-3@0.1.0-alpha.1 tripilot-model-qwen-part-4@0.1.0-alpha.1 tripilot-model-qwen-part-5@0.1.0-alpha.1
  cat node_modules/tripilot-model-qwen-part-*/artifacts/weights.part > qwen.gguf
)
for split in train validation test; do
  for variant in r0 r1 r2 r3; do
    dir="$OUT/logs/$variant/$split"
    python -m evaluation.self.bench prepare "$variant" "$split" "$OUT/corpus" "$OUT/logs"
    node "$OUT/runtime/generate.mjs" "$OUT/runtime/qwen.gguf" "$dir/inputs.json" "$dir/outputs.jsonl"
    python -m evaluation.self.bench score "$variant" "$split" "$OUT/corpus" "$OUT/logs"
  done
done
python -m evaluation.self.history "$OUT/corpus" "$OUT/logs" "$OUT/ledger"
structdoc --root "$OUT/ledger" memory-cycle development.yaml --brief
```

`history` は新しい保存先に検証履歴を再構成する。既存の実行結果を使うときは、モデルを再実行せず最後の2行だけ実行する。試験を学習用の証拠には混ぜない。CPU や推論ライブラリの差により生成結果は変わり得る。
