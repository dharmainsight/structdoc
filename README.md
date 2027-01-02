# StructDoc

**自在に扱い、つながりに気づく。**
*Structured Documents, Connected Knowledge.*

StructDoc は、文書操作エンジン **YuzuDoc** と、知識のつながりを可視化する **NenMap** を組み合わせたツールです。

YuzuDoc で Markdown と YAML の構造を保ったまま読み書きし、NenMap で YAML に記述した項目間の関係をたどれます。すべてローカルで動作します。人間はブラウザのツリーから、エージェントはCLIまたはMCPから同じ操作を利用します。既存のファイルを正本とします。専用DBへの移行や手動の索引管理は不要です。

## 記憶管理

[StructDoc 管理スキル](SKILL.md) は、作業中のコンテキストに方針と必要な原理だけを戻します。原文を保存する場合は指定した箇所をローカルに保全し、通常の取得では要約から手順、根拠へと段階的に開きます。観測と評価を追加すると、同じ原理を上位の範囲で使えるかを再計算します。人間はブラウザと NenMap、エージェントは CLI・MCP で操作できます。

リポジトリ直下の `SKILL.md` が起動手順です。スキルをディレクトリで読み込む環境では本体と参照資料を含む `structdoc/` を登録し、[起動](#起動) の手順で CLI または MCP を利用可能にします。既存のプロジェクトには [AGENTS.example.md](AGENTS.example.md) の記憶管理の節を必要に応じて組み込めます。

七科三十七道品と三学に対応する運用規約、スキーマ、評価と最適化の手順は [MEMORY.md](MEMORY.md) に記載しています。架空の実例を試すには以下を実行します。

```sh
structdoc --root demo --pretty memory-recall memory.yaml demo/other --query '限定更新' --profile summary
structdoc --root demo --pretty memory-index memory.yaml demo/other --query '部分編集'
structdoc --root demo --pretty memory-cycle memory.yaml --brief
structdoc --root demo --pretty memory-optimize memory.yaml memory-replay.yaml
```

比較には必須情報と取得した原理の一致度、返却 JSON の文字数を使います。実際の回答品質やトークン消費は、対象エージェントの実課題で別途確認します。

## 名前の由来 / Behind the names

- **YuzuDoc** の「融通（ゆうずう）」は、何ものにも妨げられず自在に通じ合うことを表す仏教語「融通無碍」に由来します。
- **NenMap** の「念（ねん）」には、一つの項目に注意を向け、そこから周囲とのつながりに気づくという思いを込めました。

**YuzuDoc** takes its name from *yūzū muge* (融通無碍), a Japanese Buddhist expression for freedom from obstruction. Move between headings and keys, and edit Markdown and YAML in place.

**NenMap** draws on *nen* (念), a Buddhist term associated with mindfulness and recollection. Start with one idea and follow its connections across a map of your knowledge.

## 起動

Python 3.10以上が必要です。ZIPを展開し、`structdoc` ディレクトリで実行してください。

```sh
python -m pip install -e .
structdoc --root demo serve
```

Windowsで `python` が使えない場合は、インストール時に `py -3` を使用します。

ブラウザで http://127.0.0.1:8765/ を開いてください。サンプルでは「システム設計 / 認証 / 権限管理」という同じパスに二つの見出しがあります。ツリーには一項目として表示され、選択すると両方の本文を読めます。「差分を確認」で更新対象を確認してから「変更を適用」を押すと、両方に変更が反映されます。

`--root` に対象リポジトリのパスを指定すれば、その中のMarkdownとYAMLを操作できます。UIサーバーはループバックアドレスのみにバインドします。終了するには Ctrl+C を押してください。

## NenMap で関係をたどる

「相対」では選んだ項目が中央に移動します。「絶対」に切り替えると全項目を俯瞰できます。ドラッグで回転し、拡大すると密集した項目を見分けやすくなります。項目の選択や線の絞り込みをしても、絶対座標は変わりません。

**「座標軸」** を開くと、既存の YAML の関係や項目を X・Y・Z に割り当てられます。例えば「2項目を選ぶ」で「四聖諦」と「八正道」を指定すると、それぞれに近い項目を両側に分けて見られます。⇄ で向きを反転し、「適用」で図を更新します。ファイルは自動で書き換わりません。

YAML の [`relations` で関係を定義](GRAPH.md#関係を定義する)すると、同じキーを項目間のリンクにも座標軸にも使えます。[月の満ち欠けの例](demo/lunar-cycle.yaml)では X に時間的先行、Y に含意、Z に類似を指定しています。[凡例の YAML](demo/relations.yaml)には、質料因・依存・論理的同値・所属など64種類の定義があります。

| 初期設定のない場合の軸 | 負の方向 | 正の方向 |
| --- | --- | --- |
| X（因果） | 因 | 果 |
| Y（親子） | 親 | 子 |
| Z（主客） | 主 | 客 |

各項目を同じ重みで数え、座標の平均を原点に合わせます。符号は原点から見た位置を示します。上の設定では親と子がともに正の側にあっても、子のほうが大きいY座標を取ります。同じ軸で循環や往復がある場合、その区間の向きは矢印で確認できます。索引を軸に選ぶと、各項目の索引の数で位置が決まります。[軸の選び方と YAML への保存](GRAPH.md#座標軸を選ぶ)を参照してください。

`demo/workflow.yaml` は業務上の課題と手順、`demo/dhamma.yaml` は複数の体系がつながる例です。ブラウザでファイルを選び「NenMap を開く」を押すと、因果、親子、主客の矢印をたどれます。索引では、選んだ項目と共通点のある語を紫色で強調します。

[関係と論理記号の凡例](GRAPH.md#関係と論理記号の凡例)では、因果と「ならば」の違い、必要条件と十分条件の向き、三つ以上の要素を結ぶ書き方を確認できます。[凡例の地図](demo/relations.yaml)と[月食の記入例](demo/eclipse.yaml)はどちらも NenMap で開けます。

エージェントは `structdoc --root demo graph workflow.yaml 事前確認` で起点の要約と周囲の名前・関係だけを取得できます。MCP からも同じ操作が可能です。[関係の定義と取得範囲](GRAPH.md) を参照してください。

## YuzuDoc の構造とアドレス

パスはJSON配列で表します。Markdownでは見出し名の階層、YAMLではキーと配列インデックスを使用します。

| ファイル | セレクター |
|---|---|
| design.md | `["システム設計","認証","権限管理"]` |
| config.yaml | `["system","auth","enabled"]` |
| config.yaml | `["system","auth","methods",0]` |

空配列 `[]` は文書ルートです。Markdownの見出し名はインラインMarkdownを含む元の表記に完全一致させます。同じパスが複数ある場合は、既定で全件を取得・更新します。`occurrence=1` などを指定すれば、一件だけを対象にできます。出現番号は文書内の順序に対応するため、ファイルのバージョンによって変わることがあります。

### 深さ

| depth | 読み込み範囲 |
|---:|---|
| 0 | 対象自身 |
| 1 | 対象自身と直下の子 |
| 2 | さらに一階層下の子 |
| -1 | 対象以下の全階層。出力上限あり |

Markdownの本文は、その見出しの直後から次の見出しの直前までです。子見出しの本文を重複して含めません。YAMLのマッピングや配列は子ノードとして展開され、値を持つ末端ノードから元の記述を取得します。`index` は本文を返さず、ノード名・位置・子ノード数などの構造情報を返します。

### 更新範囲

Markdownは対象見出し自身の本文だけを置換・追記・先頭追加します。子見出しは保持されます。見出し構造を変える編集は拒否します。

YAMLは指定ノードの値または子ツリーを置換します。元のテキストの範囲を特定し、その範囲だけを編集します。編集後に構文を解析し、意図した値以外の構造や値が変化していないか確認します。インラインの値に複雑な構造を入れる場合はフロー形式に変換することがあります。置換範囲内のコメントや書式の保持は保証しません。

## CLI

HTMLを書き出す map 以外の文書操作コマンドはJSONを返します。見やすく整形するには `--pretty` をコマンド名の前に指定します。以下の引用符はPOSIXシェルおよびPowerShell 7の構文を想定しています。

### 構造を見る

```sh
structdoc --root demo --pretty index design.md --depth 1
```

### 部分読み込み

```sh
structdoc --root demo --pretty read design.md --selector '["システム設計","認証","権限管理"]' --depth 0
structdoc --root demo --pretty read config.yaml --selector '["system","auth"]' --depth 1
```

YAMLの選択ノードを編集用のソースとして取得するには、明示的に `--source --depth -1` を指定します。

```sh
structdoc --root demo read config.yaml --selector '["system","auth"]' --source --depth -1
```

### 検索

```sh
structdoc --root demo search '権限' --file design.md --scope label
structdoc --root demo search 'oauth|api_key' --regex --scope content --glob '*.yaml'
```

検索範囲は名前、パス、本文・値、またはすべてのいずれかです。ファイル指定を省略するとワークスペース内を検索します。`--selector` で検索対象の階層を絞れます。

### 更新する

まず差分を取得してください。

```sh
structdoc --root demo preview config.yaml --selector '["system","auth","enabled"]' --content false
```

差分と一致件数を確認し、返された `version` を使って更新します。

```sh
structdoc --root demo apply config.yaml --selector '["system","auth","enabled"]' --content false --version '<version>'
```

長い本文を入力する場合は `--content-file FILE` を使用できます。標準入力から受け取るには `--content-file -` を指定します。

## MCP

```sh
python -m pip install -e ".[mcp]"
```

MCPクライアントが起動するコマンドは `structdoc --root <対象リポジトリ> mcp` です。絶対パスで設定する方が安全です。

stdio方式の設定例です。

```json
{
  "mcpServers": {
    "structdoc": {
      "command": "structdoc",
      "args": ["--root", "C:/path/to/repository", "mcp"]
    }
  }
}
```

設定の格納場所と形式はMCPクライアントごとに異なります。`structdoc` がPATHにない場合は、実行ファイルの絶対パスを指定してください。エージェント向けの運用ルール例は `AGENTS.example.md` を参照してください。

## 共通API

CLI、MCP、HTTP UIの文書操作は同じ `Workspace` エンジンを使用します。

| 操作 | 主な入力 |
|---|---|
| files | glob |
| graph | file, node, family, depth, max_nodes, max_chars |
| index | file, selector, depth, occurrence, max_nodes |
| read | file, selector, depth, occurrence, max_chars, max_nodes, source |
| search | query, file, glob, selector, regex, scope, limit |
| preview | file, selector, content, operation, occurrence, version |
| apply | file, selector, content, operation, occurrence, version |

Pythonから利用する場合は次のように呼び出せます。

```python
from structdoc import Workspace

w = Workspace("demo")
r = w.read("design.md", ["システム設計", "認証", "権限管理"], depth=0)
assert r["match_count"] == 2
```

HTTPのエンドポイントは `POST /api/{操作名}` です。引数をJSONオブジェクトにして送信します。ブラウザUIはルートページで取得するランダムなリクエストトークンを `X-Structdoc-Token` ヘッダーに指定します。外部UIが組み込む場合はPython APIを直接呼び出すか、同じローカルHTTPサーバーから配信するUIの実装を参考にしてください。

読み込み結果の `nodes` には `selector`、`occurrence`、`kind`、`line`、`child_count` と必要に応じて `content`・`children` が含まれます。本文の文字数とノード数の出力上限を指定できます。上限で切り詰めた場合は `truncated: true` を返します。文字数上限は本文に対するもので、JSON全体のトークン数を厳密に保証するものではありません。MCPの応答はコンパクトなJSON文字列です。

## 安全性と制約

- 更新時はファイルのSHA-256を照合し、変更があれば拒否します。書き込みは一時ファイルからのアトミックな置換を使用します。別プロセスから同時に行われる書き込みの競合を完全には排除できません。
- UTF-8、4 MiB以下のファイルが対象です。ワークスペース外へのアクセスを拒否します。
- YAMLの複数文書、アンカー・エイリアス、複雑なマッピングキー、同名キーは未対応です。PyYAMLの型解釈に依存します。Markdownのfrontmatterは前置きとして保持しますが、個別のYAMLノードには展開しません。
- 正規表現による検索はローカルの信頼できる入力を前提とします。検索時間の厳密な上限は設けていません。
- ツール内部ではファイル全体を読み込みます。エージェントに返す情報の範囲だけを制限する設計であり、ディスクの部分読み込みやコンテキストからの既読情報削除を保証するものではありません。
- 現バージョンは試作です。関係マップの起動・描画はChromiumで確認しています。Windows上の動作は未検証です。

## テスト

```sh
python -m unittest discover -s tests -v
```

構造取得、深さ指定、同名見出しの一括置換、子見出しの保持、YAMLのスカラーと子ツリーの置換、CRLF・コメントの保持、競合検知、検索、出力制限、HTTP経由の操作を検証するテストを同梱しています。

[StructDoc 自身を使った開発実験](evaluation/self/README.md) では、3種類の取得方法を試し、ローカルモデルの実際の入出力トークンと根拠付き正解数を比較しました。実験用のコードと記録の再構成手順は通常の機能から分けています。

## 七科三十七道品のサンプル

[公開ページ](https://www.teebusinessinsights.com/bodhipakkhiya-dhamma.html#term-map)の135項目を、因果21本、親子149本、主客8本、索引40組で結びました。五根と五力の下には、それぞれの働きがどこに現れるかを親子の線で示しました（[相応部48.8](https://suttacentral.net/sn48.8)、[増支部5.15](https://suttacentral.net/an5.15)）。四預流支には、[相応部55.5](https://suttacentral.net/sn55.5)にある親近善士・聴聞正法・如理作意・法随法行を置きました。四不壊浄の下には、[相応部55.1](https://suttacentral.net/sn55.1)で預流者が備えると説かれた四つを置きました。demo/dhamma.yaml では四聖諦から始まります。demo/bodhipakkhiya/terms.yaml をNenMapで開くと、八正道から正思惟の三つの枝をたどれます。labels.json の列は英語、韓国語、繁体字、スペイン語、ポルトガル語、パーリ語、サンスクリット語のデーヴァナーガリー表記とローマ字表記です。

main の更新ごとに .github/workflows/nenmap.yml がテストし、python build_sample.py で多言語版（structdoc/nenmap.js と nenmap.css）と標準版（graph.render_map と map.html）を同じグラフから生成します。成功した版だけを nenmap-live ブランチの nenmap.json に保存します。標準版の変更は公開ページの「NenMap」で確認できます。多言語版の表示を変更するときは nenmap.js と nenmap.css を編集してください。配信形式を変えるときは先に読み込み側で新旧両方に対応します。
