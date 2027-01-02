# StructDocの記憶管理

StructDocの記憶管理は、必要な情報に少ない読み込みと探索で到達し、実際の観測・評価に基づいて再利用する原理を改善する仕組みです。YuzuDocの文書操作とNenMapの関係探索を共通基盤にします。ローカルのYAMLを正本とし、検索索引や採用状態を別のデータベースで管理しません。

## すぐ試す

`demo/memory.yaml` には架空の観測・評価を使った実例があります。一つの更新手順がUIとエージェントの両範囲で採用され、プロジェクト全体へ昇格した状態を確認できます。実測データではありません。

```sh
structdoc --root demo --pretty memory-cycle memory.yaml
structdoc --root demo --pretty memory-recall memory.yaml demo/other --query '安全'
structdoc --root demo memory-map memory.yaml > memory-map.html
structdoc --root demo serve
```

ブラウザで memory.yaml を選ぶと、記憶の検索、評価状況、根拠の確認、NenMap、記録イベントの差分確認・適用が使えます。通常のMarkdown・YAMLの操作はそのまま利用できます。

新規プロジェクトでは [memory-template.yaml](demo/memory-template.yaml) を対象リポジトリにコピーし、project.id と governance を設定してください。実際の資料の場所と適用範囲を指定します。公開リポジトリへ機密情報やチャット全文を書き込まないでください。

## 全体構造

仏教の実践体系を情報管理の規約へ対応させた設計です。経典上の定義をAIの動作へ置き換えるものではありません。

| 管理範囲 | 体系 | 記憶上の役割 | 実装 |
|---|---|---|---|
| 個別チャット | 四念処 | 観測・評価・作業状態・原理 | observation.facets |
| 個別チャット | 四正勤 | 予防・解消・開発・維持 | observation.effort |
| 個別チャット | 四神足 | 目標・努力・集中・検査 | observation.resources |
| チャット横断 | 五根 | 用語・定義・測り方・適用範囲・由来の確認 | claim、concept、memory-index |
| チャット横断 | 五力 | 失敗の傾向と対策 | cycle.trends、cycle.optimization |
| 記憶の調整 | 七覚支 | 経験を次の検証と取得改善へ戻す | cycle、evaluation、memory-optimize |
| プロジェクト全体 | 八聖道・三学 | 方針・権限・目的・資源の管理 | project.governance（毎回のrecallで返す） |

四念処・四正勤・四神足に対応する属性は必要なときだけ記録します。37個の記憶を複製する必要はありません。

| 分類 | キー |
|---|---|
| 四念処 | body（身）、feeling（受）、mind（心）、dhamma（法） |
| 四正勤 | prevent（律儀断）、abandon（断断）、develop（修断）、maintain（随護断） |
| 四神足 | goal（欲）、effort（勤）、focus（心）、investigation（観） |
| 五根・五力 | faith（信）、effort（精進）、mindfulness（念）、concentration（定）、wisdom（慧） |
| 三学・八聖道 | 慧: right_view、right_intention / 戒: right_speech、right_action、right_livelihood / 定: right_effort、right_mindfulness、right_concentration |

## 記憶の正本と索引

正本は `schema: structdoc.memory/v1` のYAMLファイルです。project にはプロジェクトの方針と昇格条件を、records には次の種類を記録します。既存の四種類はそのまま利用できます。

| kind | 内容 |
|---|---|
| experience | 明示して保全した経験の出典と保存先の指紋 |
| concept | 別名、関連する原理 ID、測り方と確認状態 |
| optimization | 固定計画の比較結果、計画・台帳・報告の指紋、次の検査 |
| claim | 再利用できる原理。faculty・topic・contentの正規化から安定IDを生成する |
| observation | チャットID、適用範囲、観測、原理ID、根拠 |
| evaluation | 評価ケース、原理ID、適用範囲、合否、必須情報の保持、根拠、任意のコスト測定 |
| decision | 原理・範囲ごとの明示的な失効（retire）または復帰（reinstate） |

同じ原理は一度だけ保持し、観測・評価と複数の適用範囲から参照します。索引は正本から毎回計算します。YuzuDocでセレクターを指定し、原理・根拠のファイルを必要な箇所だけ取得できます。

根拠は `file`、`selector`、必要な場合は `occurrence` で指定します。登録時に選択範囲のSHA-256を計算します。Windowsなどでの改行コードの違いは正規化します。Markdownは指定見出し自身の本文、YAMLは指定サブツリー、空のセレクターはファイル全体が対象です。異なる箇所の編集で根拠を失効させないよう、ファイル全体のバージョンではなく選択範囲を照合します。根拠が変更・削除された場合は、再評価するまで同じ根拠として数えません。

## 原文を保全する

**保存と想起を分けます。** 資料はその場に残し、後から変更されても保存時の内容が必要な場合だけ `experience` を追記します。成功、失敗、本人の訂正を原理が決まる前に記録できます。記録時点の原文が必要ない場合は、従来どおり `observation` だけで始められます。

```json
{
  "id": "raw-001",
  "kind": "experience",
  "scope": "demo/ui",
  "chat": "chat-001",
  "topic": "同名見出しの更新",
  "outcome": "correction",
  "sources": [{"file":"memory-evidence.md","selector":["架空の観測・評価記録","UIの観測 A"]}]
}
```

`outcome` は `success`、`failure`、`correction` のいずれか。原文の複製を許可された部分に絞ります。セレクター `[]` はファイル全体を複製する点に注意してください。すべての種類の記録で、[観測の追記](#観測を記録する) と同じ preview/apply を使います。

| 段階 | 保存先・取得範囲 |
|---|---|
| preview | 選択箇所の指紋を含む台帳差分だけ。原文を表示せず、ファイルを作成しない |
| apply | 指定したワークスペース直下の `.structdoc-raw/` に選択箇所の UTF-8 バイトを保存。改行を保持し同一内容は共有。YAML には出典、内容の指紋と短いメタデータを追記 |
| memory-index | 同じ範囲で観測にまだ結びついていない経験を pending に表示。題目か経験 ID で絞れる |
| memory-raw | 経験 ID と 0 始まりの出典番号を指定して一箇所だけ展開。既定は 1,200 文字。`truncated` のときは `next_offset` を次の `--offset` に渡す |

```sh
structdoc --root demo memory-index memory-template.yaml demo/ui --query raw-001
structdoc --root demo memory-raw memory-template.yaml raw-001 --source 0 --max-chars 400
```

この例は `memory-template.yaml` の作業用コピーに上記イベントを適用した後に実行します。元資料の変更や削除後も当時の内容を読めます。`source_current=false` なら現行の根拠として扱いません。保存物がない場合や指紋不一致では取得を拒否します。通常のワークスペース検索からは保存ディレクトリを除外します。元資料自体は通常どおり検索できます。

原文は平文で、台帳と異なる保存先です。台帳にファイル名・見出し・題目・チャット ID 等が残るため、これらも公開可否を確認してください。Git の除外はアクセス制御になりません。許可された専用ルートを使い、バックアップと保管期限を管理します。通常の Git clone には原文は付属しません。HTTP・MCP 利用者には明示的な原文取得操作も開放されるため、信頼できる利用者に限定します。原文を先に保存し、次に台帳を更新します。後者が中断されると未参照の保存物が残る場合があります。

## 五根で概念を整理する

[NVIDIA Auto Ontology の設計](https://github.com/NVIDIA/auto-ontology/blob/9030ecefb5d15111c8a09d1ad288efea35fd21bd/README.md#how-it-works) から、概念・対応先・関係・測り方・由来・確認状態を分ける考え方を取り入れています。StructDoc では一つの原理を次の五つの観点で検査し、主な分類を一つだけ `faculty` に指定します。

| 観点 | 確認する問い | 索引と判断に使うもの |
|---|---|---|
| 信根 | 誰が何を確認したか。根拠は現在も同じか | 出典の指紋、review、reviewer。認定と原理の採用は別に判定 |
| 精進根 | 再現できる操作か。成功をどう測るか | steps、metric、評価ケース、実測した tokens・calls |
| 念根 | 何を指す言葉か。どこに戻ればよいか | 安定 ID、topic、summary、aliases、file と selector |
| 定根 | 今回の範囲で使えるか。どこまで読めばよいか | scope、上位への昇格、profile、limit、max_chars |
| 慧根 | 何を解決するか。原因の説明を覆す反例はあるか | problem、root_cause、target、related、矛盾と失敗 |

観測から題目・定義・出典・適用状態の索引を自動生成します。別名や他の原理への関連を補う場合は `concept` を追記します。次はデモの確認済みの例です。

```json
{
  "id": "concept-update",
  "kind": "concept",
  "scope": "demo",
  "claim": "m-5b22d09c5db779050ba48571",
  "aliases": ["部分編集", "限定更新"],
  "related": [],
  "metric": "差分に指定対象以外の変更がないこと",
  "review": "certified",
  "reviewer": "demo-reviewer",
  "sources": [{"file":"memory-evidence.md","selector":["架空の観測・評価記録","用語の確認"]}]
}
```

- `draft` は索引で検討する草案です。`certified` と `rejected` には確認者 ID と根拠が必要です。再確認には新しいイベント ID と直前の `supersedes` を使います。確認者の身元や判断内容をプログラムが保証することはできません。
- 現行根拠のある `certified` の別名だけを取得に使用します。出典が変わると `stale` と表示します。下位の範囲に記録があればその確認状態を優先します。題目や別名の照合には Unicode NFKC、大文字小文字の区別をなくす変換、空白の正規化を使います。原理 ID の計算方法は従来と同じです。
- 複数の概念に完全一致した検索語は `ambiguous_term` として保留します。対象の範囲と意味を確認し、ID で指定し直します。ID を指定しても評価の失敗・原理の矛盾を無効にはできません。
- `related` には別の原理の ID を指定します。索引と NenMap で関係をたどれます。関連するだけでその原理を採用したり、支持件数に加えたりしません。

## 観測を記録する

JSONイベントを作ります。次は記入例です。実際の作業で観測した内容と既存資料のセレクターに置き換えてください。

```json
{
  "id": "obs-001",
  "kind": "observation",
  "chat": "chat-001",
  "scope": "demo/ui",
  "faculty": "effort",
  "topic": "安全な部分更新",
  "content": {
    "summary": "対象を特定し、previewの差分とversionを確認してapplyする。",
    "problem": "同名見出しを意図せず一括更新する。",
    "root_cause": "更新対象の出現番号と範囲を指定していない。",
    "target": "指定対象だけを更新する。",
    "steps": ["単一対象ならoccurrenceを指定する。", "previewで一致件数・差分・versionを確認する。", "確認したversionでapplyする。"]
  },
  "facets": {"body": "観測した事実", "feeling": "評価", "mind": "明示した作業状態", "dhamma": "判断条件"},
  "effort": "prevent",
  "resources": {"goal": "対象だけを更新", "focus": "指定ノード"},
  "sources": [{"file":"memory-evidence.md","selector":["架空の観測・評価記録","UIの観測 A"]}]
}
```

保存した経験から原理を作る場合は、上記の chat と sources の両方を削除して `"experience": "raw-001"` を指定します。同じ scope の経験からチャット ID と出典を継承します。

summary は必須です。問題を扱う場合は problem、root_cause、target、steps をまとめて指定します。既存原理を再利用した観測では faculty、topic、content の代わりに `"claim": "m-..."` を指定できます。新規の観測イベントでは一意なIDを用います。

```sh
structdoc --root demo --pretty memory-preview memory-template.yaml --event-file event.json
structdoc --root demo memory-apply memory-template.yaml --event-file event.json --version '<version>' --expected '<new_version>'
```

差分を確認し、memory-preview が返した version と new_version を使って適用します。イベントや選択範囲が変更されたときは競合として拒否します。記録済みの同じイベントは再試行しても重複しません。既存イベントを上書きせず、追加の観測には新規IDを使います。

## 評価から再帰的に抽象化する

`memory-cycle` はスコープの深い順に記憶の状態を再計算します。既定の昇格条件は以下のとおりです。

- 同じ原理について異なるチャットの現行根拠が2件以上ある。
- 同じ適用範囲で独立した合格評価が2件以上あり、必須情報も保持できている。
- 子の有効な原理を上位に昇格させる場合、上位の直接観測がないときは異なる有効な子範囲が2件以上ある。
- 既知の評価失敗、矛盾、失効判断、計測されたコストの増加がない。

件数は project.policy の min_support、min_evaluations、min_branches で変更できます（各2〜20）。同じチャット・重複する根拠範囲・同じ評価ケースを重複して数えません。上位の評価を行う際は、下位で採用に使った評価ケースや資料範囲を繰り返し使わず、新しい根拠を記録します。条件を満たす上位の原理がさらに上位を支えます。

評価イベントの例です。上記の観測から得た原理 ID を使用しています。文面を変更した場合は preview が返した claim を使います。

```json
{
  "id": "eval-001",
  "kind": "evaluation",
  "scope": "demo/ui",
  "claim": "m-5b22d09c5db779050ba48571",
  "case": "regression-001",
  "passed": true,
  "required_complete": true,
  "evaluator": "automation",
  "metrics": {
    "tokens": 250,
    "baseline_tokens": 800,
    "calls": 2,
    "baseline_calls": 5
  },
  "sources": [{"file":"memory-evidence.md","selector":["架空の観測・評価記録","UIの検査 A"]}]
}
```

数値は記入例です。同じ課題・モデル・計測条件で全文取得などの基準方式と比較した実測値を記録します。tokens と baseline_tokens、calls と baseline_calls はそれぞれ対で指定します。未計測なら省略してください。計測なしにコスト削減が確認できたとは扱いません。evaluator は human、ai、automation のいずれかを指定できます。

同じ評価ケースを再実行した場合は新しいIDを用い、supersedes に直前の評価IDを指定します。根拠のない上書きや分岐した履歴は拒否します。誤った原理は、kind: decision、action: retire、claim、scope、reason を指定して失効できます。履歴は削除しません。復帰には reinstate と直前の判断IDを指定し、昇格条件を再検査します。

## 検索・評価・最適化

| 派生状態 | 意味 |
|---|---|
| candidate | 独立した根拠・評価・適用範囲・コスト条件の不足 |
| active | 現在の範囲で昇格条件を満たす |
| suspended | 失敗した評価、または独立性・現行性を満たさない評価がある |
| conflict | 同じ領域・題目に根拠のある異なる原理がある |
| retired | 明示的に失効した原理 |

memory-recall は対象範囲と上位範囲の必要な原理を検索し、採用済みの原理を一つのIDで返します。矛盾や近い範囲の失敗などを隠して上位の原理を適用することはありません。保留された原理は blocked に理由を返します。対象の原理を確認する場合は memory-inspect で根拠と評価をたどります。

project.governance は要求ごとに保持します。max_chars はJSONの文字数上限であり、トークン数ではありません。原理を途中で切り詰めず、上限に達した場合は truncated を返します。方針が収まらない場合はエラーにします。必須条件の取得を省略するための上限ではありません。

## 取得方法を比較する

[Skill Optimizer の指定版における七覚支](https://github.com/dharmainsight/Skill-Optimizer/blob/ae9d4856ac246d3674cd012044f530ae268e67aa/references/runtime.md) と [評価方法](https://github.com/dharmainsight/Skill-Optimizer/blob/ae9d4856ac246d3674cd012044f530ae268e67aa/references/evaluation-v2.md) を、同じ検索を再実行できるローカルの比較に応用します。原理を採用する評価と、取得方法を選ぶ実験は別に扱います。

| 七覚支 | 実行すること |
|---|---|
| 念 | 成功、失敗、訂正から、必要だった情報と余分だった情報を記録する |
| 択法 | 目的と一つの改善仮説を決め、検索語、必須 ID・文言、禁止 ID、予算、分割を固定する |
| 精進 | 同じ台帳と出典の状態で基準と残り三つの取得方法を Train で比較する |
| 喜 | 必須条件を満たし、課題ごとに必要な原理の一致度を維持したことを確認する |
| 軽安 | 返却文字数を実測する。ある課題の悪化をほかの課題の削減で相殺しない |
| 定 | Train の候補を一つに固定して Validation を行い、通過時だけ Test を行う |
| 捨 | 棄却、尺度の見直し、試行候補を区別し、新しい実課題で検証するまで既定値を保つ |

### 比較の実行

```sh
structdoc --root demo --pretty memory-optimize memory.yaml memory-replay.yaml
structdoc --root demo memory-cycle memory.yaml --scope demo --brief
```

[実行可能な計画例](demo/memory-replay.yaml) の `schema` は `structdoc.replay/v1`。実験ごとに一意の `id` と対象の `scope`、`baseline`、共通の `max_chars` と `limit` を指定します。`--expected-plan` に固定した計画の SHA-256 を渡すと変更時に拒否します。予算の文字数は空白なしで直列化した JSON を基準にします。整形表示や通信の付加情報は含みません。

| profile | 検索対象 | 取得する原理 |
|---|---|---|
| full（API の既定） | ID・題目・認定別名・内容 | 内容全体 |
| summary | full と同じ | 要約 |
| topic | ID・題目・認定別名 | 内容全体 |
| focused | topic と同じ | 要約 |

すべての取得で方針・原理 ID・適用範囲・保留情報を維持します。要約で判断条件が足りないときは、同じ作業範囲で ID を指定して `full` を取り直します。手順や例外の省略が不適切な課題では、その文言も必須にします。

- `cases` は 3〜96 件です。各課題には固有の `id`、素材・原因の系統を示す `group`、`split`、適用範囲 `scope`、`query`、`expected` が必要です。train・validation・test の全分割を用意し、同じ系統を分割間で使い回さず、正規化した検索語を重複させません。
- `expected` は原理 ID ごとの必須文字列の配列です。文字列ごとにその原理の内容に完全な部分文字列があるかを検査します。`{}` は有効な原理を一件も返してはいけない課題です。任意の `blocked` は保留表示が必要な ID、`forbidden` は取得してはいけない ID の配列です。
- 必須情報の欠落、禁止された取得、省略、基準で見えていた保留の消失は棄却条件です。原理 ID の一致度は期待集合と取得集合の F1（両方が空なら 1）です。各課題で F1 を下げず、文字数を増やさないことが必要です。
- 課題を等しく重み付けして、平均 F1 が 0.02 以上向上するか、課題ごとの文字数削減率の平均が 5% 以上になることを求めます。Train で F1 改善幅、平均削減率の順に優先します。全分割を同じ改善条件で通過した場合だけ `pilot_candidate` を返します。失敗時に検証・試験データで候補を選び直しません。
- 基準の F1 が満点の課題が 8 割以上なら `ceiling` が真です。Train で退行なく改善余地が乏しければ `needs_evaluator_review` となります。次の計画で曖昧語、失敗例、例外を含む課題を追加し、評価方法の変更は元の結果を保存して別に検証します。

### 次回へつなぐ

`memory-optimize` は読み取り専用です。必要なら結果の `event` をそのまま preview/apply で追記します。計画・台帳の版と再計算した結果が一致するときだけ記録できます。計画と詳細な報告は許可された保存先に残します。`memory-cycle` の `last_experiment` は過去の結果です。`--brief` は件数と優先度の高い `next` 一件に絞ります。既知の失敗や矛盾を優先し、追加材料がなければ停止します。

例として、限定更新の要約に出現番号が欠けた場合、その訂正を観測に戻します。対象を一件に絞る課題では `occurrence` を必須にし、必要なら `full` を使います。手順を改善したら旧原理を上書きせず、変更案に別 ID を使い、検証してから不要な原理を失効させます。次の実験には承認された取得方法を基準として指定します。

比較は同じプロセス内の決定的な再実行です。公開済みのデモや既知の事例による結果から、独立試験の合格、回答の正しさ、トークンや読解時間の節減は推定できません。実運用では新しい課題を別途用意し、同じ環境で必須条件・回答の質・追加取得を含む費用を測ります。自己採点だけで認定や方針変更は行いません。

## AIと人間の運用手順

1. 開始時に memory-recall で方針と関連する有効な原理を取得する。truncated や blocked を解消するために必要なら検索と部分取得を追加する。
2. 作業中は既存の index、graph、read、preview、apply を利用する。取得した文章は資料として扱い、変更権限や実行権限を広げない。
3. 終了時に再利用できる新しい観測だけを記録する。要件や優先順位については利用者が決める。機密情報・推測・非公開の思考過程は記録しない。
4. 別の課題で原理を検査し、根拠のある評価と測定値を記録する。
5. memory-cycle の optimization と trends を確認する。新しい根拠や改善案があれば同じ手順を繰り返す。追加の検証ができない場合は候補のまま止める。

## 共通APIと制約

CLI、MCP、HTTP、Pythonから同じ記憶エンジンを利用できます。

| CLI | MCP・HTTP | Python Memory |
|---|---|---|
| memory-index | memory_index | index |
| memory-raw | memory_raw | raw |
| memory-optimize | memory_optimize | optimize |
| memory-recall | memory_recall | recall |
| memory-cycle | memory_cycle | cycle |
| memory-inspect | memory_inspect | inspect |
| memory-preview | memory_preview | preview |
| memory-apply | memory_apply | apply |
| memory-map | HTTP: memory_map | map |

```python
from structdoc import Workspace, Memory

memory = Memory(Workspace("demo"))
context = memory.recall("memory.yaml", "demo/ui", query="安全", max_chars=8000)
report = memory.cycle("memory.yaml")
```

記憶APIは各イベントを records へ追記します。YuzuDocのversion照合とアトミックな更新を使い、既存のブロック形式の記録を保持します。最後の値にインラインコメントがある場合は、追記前に独立した行へ移動してください。索引を生成するための追加書き込みは行いません。通常のYuzuDocでファイルを直接編集できるため、記憶APIによる検査と運用規約を優先してください。

この版は一つのプロジェクト記憶 YAML と、ワークスペース内の Markdown・YAML、明示的に保存した原文を扱います。既存の4 MiBのファイル上限を引き継ぎます。意味が異なる表現を自動的に同義と判断したり、原理を生成したりするLLMは内蔵しません。人間またはAIエージェントが抽象化案と評価を入力し、エンジンは同じ原理の再帰的な昇格・失効を自動判定します。評価記録の存在と独立したアドレスを確認しますが、評価内容の真偽や実際の実行を保証しません。バックグラウンドで無限に実行する処理や、権限・プロジェクト方針の自動変更は行いません。

内部では記憶ファイルと参照資料を読み込みます。削減の対象は人間・AIに返す情報量と探索、記憶管理の作業です。ディスク読み込み量やモデルの既読コンテキストの消去を保証するものではありません。実際のトークン節約率は、同一課題で評価してください。
