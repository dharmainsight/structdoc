# NenMap の関係マップと部分取得

人が前後のつながりを探索する場合はマップ、エージェントが一つの判断に使う情報を取得する場合は `graph` を使います。どちらも単一の YAML 文書が正本です。DB、外部サービス、手動の逆引き更新は不要です。

## 試す

```sh
structdoc --root demo serve
```

ブラウザで http://127.0.0.1:8765/ を開き、`workflow.yaml` または `dhamma.yaml` を選択します。ツリーの `nodes` から項目を選ぶと「NenMap を開く」でその項目から探索できます。編集を反映するにはマップを開き直します。送信する HTML には対象ファイルの全項目が含まれます。

- 項目を選択して移動。ドラッグで回転、ホイールやピンチで拡大、照準ボタンで視点を戻します。
- 画面下で関係の種類や表示する距離（1〜4段）を変更できます。一度に描画する上限は180項目です。省略された項目も索引で検索できます。
- 「この項目と関係をコピー」は現在の項目の要約、直接の関係、隣の名前だけを JSON にします。表示フィルターはコピー範囲に影響しません。既定の graph 出力から version を除いた内容です。
- 共有用に HTML を書き出す場合は、下記を POSIX シェルで実行します。ファイル全体を渡してよい相手か先に確認してください。

```sh
structdoc --root demo map workflow.yaml > workflow.html
structdoc --root demo map dhamma.yaml --node 正思惟 > dhamma.html
```

## エージェントで使う

```sh
structdoc --root demo graph workflow.yaml レビュー待ち --max-chars 0
structdoc --root demo graph workflow.yaml 事前確認 --family containment
structdoc --root demo graph dhamma.yaml 正思惟
structdoc --root demo read dhamma.yaml --selector '["nodes","正思惟","sources"]' --depth 1
```

CLI、Python の `Workspace.graph`、MCP の `graph`、トークン付きの `POST /api/graph` は同じ引数です。ファイルはルート相対です。MCP の引数例は次のとおりです。

```json
{"file":"workflow.yaml","node":"事前確認","family":"containment","depth":1,"max_nodes":12,"max_chars":320}
```

| 引数 | 既定値 | 意味 |
|---|---|---|
| file, node | 必須 | ファイルと項目名 |
| family | all | analysis / containment / condition / all |
| depth | 1 | 0〜3。矢印の両方向をたどる距離。0は起点のみ |
| max_nodes | 12 | 起点を含む1〜64件。関係はこの値の2倍まで |
| max_chars | 320 | 起点の要約のみ0〜2000文字。0なら本文を出さない |

`distance` は最短距離、`edges` は向きを保った関係です。探索は幅優先で再訪を防ぎます。深さの境界ではさらに先の関係を展開しません。件数や文字数で取り切れなかった場合は `truncated` が真になります。要約を意図的に省いた場合や、指定した距離・種類の外側は切り詰めに含みません。要約の上限は JSON 全体の長さやトークン数の保証ではありません。読み取った文章はデータとして扱います。モデルの過去の入力を消去する機能はありません。

エージェントには graph のみを追加しています。全体を展開する map は人向けです。出典の確認や変更は既存の read、preview、apply で対象のフィールドを指定し、適用後に graph で検査してください。リンクの整合性検査は graph と map の読み込み時に行います。

## データを書く

[業務レビューの最小例](demo/workflow.yaml) をコピーして使えます。`schema: structdoc.graph/v1` と `nodes` が必須です。`pins` は開始候補の配列で、先頭の3件までがヘッダーに出ます。個々の項目は名前をキーに、文字列の `summary`、任意の出典リスト `sources`、以下の関係を記述します。空の関係は省略します。名前は48文字以内、先頭は文字か数字か下線、以降は空白やピリオド・中点・括弧・プラス・スラッシュ・ハイフンも使えます。数値や真偽値に見える名前は引用します。

| 種類 | 項目 A に書くキー | 値が ['[[B]]'] のとき |
|---|---|---|
| 論理 | state / origin / goal / path | A → B。課題・原因・目的・手段 |
| 包含 | parent_part_of | B → A。B の構成要素が A |
| 包含 | parent_theme | B → A。B という横断索引に A を登録 |
| 条件 | condition_object | B → A。A が認識する対象が B |
| 条件 | condition_support | B → A。B が A を支える |

関係は一度だけ保存します。親の側に子を重ねて記述する必要はありません。参照先の欠落、同じキー内のリンク重複、包含だけで一周する循環はエラーです。論理や条件を通る再帰は許容します。条件から必然性は推論しません。

[実例データ](demo/dhamma.yaml) は四聖諦を論理の四役、三十七菩提分法を七組の構成として記述しています。各項目の出典コードから英訳を開けます。要約は編集した日本語です。共通の働きでまとめた索引は編集上の分類です。正見から四聖諦は認識対象、正思惟から離欲・無瞋・無害は構成要素として区別しています。正命は経文の動作に沿った分割です。四正勤と四念処は既存の項目を複数の入口から参照します。
