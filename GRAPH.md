# NenMap 4D の座標と関係の取得

`map` は StructDoc で開ける YAML から四次元座標を生成します。元の文書を変更せず、外部サービスや座標ファイルも必要ありません。`graph` は関係グラフからエージェント用の部分情報を返します。

## 試す

```sh
structdoc --root demo serve
```

ブラウザで http://127.0.0.1:8765/ を開き、YAML ファイルのツリーから項目を選び「NenMap 4D を開く」を押します。ファイルを編集した後はマップを開き直してください。CLI でも HTML と JSON を書き出せます。

```sh
structdoc --root demo map config.yaml --node '["system","auth"]' > config.html
structdoc --root demo --pretty map config.yaml --json > config.json
structdoc --root demo map workflow.yaml > workflow.html
structdoc --root demo map dhamma.yaml --node 正思惟 > dhamma.html
structdoc --root demo map upanisa.yaml --node 苦 > upanisa.html
```

HTML には描画用のコードとデータが入っています。オフラインで開けます。HTML と CLI の JSON はファイル内の全項目を含むため、共有前に秘密情報が含まれていないか確認してください。

## YAML と座標の対応

通常の YAML では、文書ルート、各キーの値、配列の各要素がそれぞれ一つの点になります。単一の値や空の配列・マッピングも扱えます。`--node` には JSON 配列でパスを渡します。`[]` はルート、`["system","auth","methods",0]` は配列の先頭です。文字列キー `"0"` と整数のインデックス `0` は区別します。対応範囲は [StructDoc の制約](README.md) と同じです。

文書ルートに `schema: structdoc.graph/v1` があれば、各 `nodes` 項目を一つの点として関係を検査します。`--node` は項目名を受け取ります。参照先の欠落や包含の循環はエラーになります。`nodes` というキーだけでグラフと判定することはありません。

| 軸 | 通常の YAML | 関係グラフ |
|---|---|---|
| X | 同じ階層で親ごとに左右へ展開 | 課題、原因、目的、手段の順。複数の役割を持つ項目は各位置の平均を基準に配置 |
| Y | ルートからの深さ | 包含の親から子へ増加。親が複数なら最も長い経路の深さ |
| Z | 画面上で点が重なりにくい奥行き | 同左。階層や論理のない支えの系列では XZ 平面上に弧を描く |
| W | 文書順。先頭の葉を −1、末尾を ＋1 とし、親は子孫の範囲の中央。葉が一つなら 0 | `condition_support` で支える側から支えられる側へ増加。関係がない項目は 0 |

通常の YAML では W は因果を表しません。関係グラフでは、支え合って循環する項目を同じ W にまとめます。循環をまとめた後、各項目に入る最長経路の長さを a、出る最長経路の長さを b として、W を `(a − b) / max(1, a + b)` で計算します。`condition_object` や論理の「原因」だけで支えの関係を補うことはありません。

[依止経の例](demo/upanisa.yaml) は SN 12.23 の支えの関係を23項目・22本の矢印で示します。無明は W = −1、苦は 0、尽智は ＋1 です。日本語の訳語と要約は例示用です。

## 操作と書き出し

- ドラッグで三次元の視点を回転し、ホイールやピンチで拡大します。四次元透視投影では X–W、Y–W、Z–W の平面を選び、0° から 180° に回すと青と赤の箱の内外が入れ替わります。「表示」からシュレーゲル図に切り替えると、外側の箱を固定して投影中心までの距離を調整できます。
- すべての項目を配置し、表示領域に応じてラベルの数を調整します。検索、直接の関係、起点と履歴から移動できます。「経路」は矢印の向きを問わず最短経路を探します。「支え」は前後の条件をたどります。
- `map --json` の `coords` は項目 ID から回転前の `[x,y,z,w]` への対応、`selectors` は同じ ID から元のパスへの対応です。`w_basis` は `document_order` または `condition_support` です。同じ入力なら選択や視点によらず同じ座標になります。「表示」からは座標・パスのみの JSON や図の PNG も保存できます。
- 通常の YAML の `source` は値の原文です。配列とマッピングのプレビューは先頭1,500文字までで、省略時は `source_truncated` が真になります。各末端の値は個別に確認できます。
- 「この項目と関係をコピー」は要約と直接の関係を JSON で取得します。関係グラフの場合、既定の `graph` 出力から `version` を除いた内容です。表示フィルターはコピー範囲に影響しません。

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

## 関係グラフを書く

[業務レビューの最小例](demo/workflow.yaml) をコピーして使えます。`schema: structdoc.graph/v1` と `nodes` が必須です。`pins` は開始候補の配列で、先頭の3件までが「起点と履歴」に出ます。個々の項目は名前をキーに、文字列の `summary`、任意の出典リスト `sources`、以下の関係を記述します。空の関係は省略します。名前は48文字以内、先頭は文字か数字か下線、以降は空白やピリオド・中点・括弧・プラス・スラッシュ・ハイフンも使えます。数値や真偽値に見える名前は引用します。

| 種類 | 項目 A に書くキー | 値が ['[[B]]'] のとき |
|---|---|---|
| 論理 | state / origin / goal / path | A → B。課題・原因・目的・手段 |
| 包含 | parent_part_of | B → A。B の構成要素が A |
| 包含 | parent_theme | B → A。B という横断索引に A を登録 |
| 条件 | condition_object | B → A。A が認識する対象が B |
| 条件 | condition_support | B → A。B が A を支える |

関係は一度だけ保存します。親の側に子を重ねて記述する必要はありません。参照先の欠落、同じキー内のリンク重複、包含だけで一周する循環はエラーです。論理や条件を通る再帰は許容します。条件から必然性は推論しません。

[実例データ](demo/dhamma.yaml) は四聖諦を論理の四役、三十七菩提分法を七組の構成として記述しています。各項目の出典コードから英訳を開けます。要約は編集した日本語です。共通の働きでまとめた索引は編集上の分類です。正見から四聖諦は認識対象、正思惟から離欲・無瞋・無害は構成要素として区別しています。正命は経文の動作に沿った分割です。四正勤と四念処は既存の項目を複数の入口から参照します。
