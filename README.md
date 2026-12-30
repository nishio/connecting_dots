# ConnectingDots — implementation (central store)

西尾泰和の **Dots（検証可能な事実カード）/ Stories（並び＋語り）** を JSON で保持し、
静的HTML と **AI クロール面 `dots.json`** を生成する中央実装リポジトリ。

設計の正典は ConnectingDots の設計メモ（非公開の wiki、別リポジトリ）。主要決定:
- 単一フラットプール（ドメイン非分割、ドメインは tags/Story所属で回収）
- 孤児 Dot も一級市民（どの Story にも属さない Dot も dots.json / per-Dot URL に載る）
- クロール面は Web 配信成果物、canonical は nhiro.org、`llms.txt` はルート（サイト側に検索は持たない）
- `status` フィールドなし（候補=別ファイル `candidates/*.jsonl`、受理=`dots.json`、区別は location）
- deploy: ソースは中央（このrepo）、View は宛先別 federated（自己紹介→nhiro.org / Plurality史→dd2030）

## 使い方
```
python3 build.py   # dots.json + story-*.json → build/（HTML + dots.json/sitemap/llms.txt）
```

- Dot / Story の ID は英数字・`_`・`-` だけ。同じ種類の中で重なると（大文字・小文字だけの違いも含む）、両方の位置を示して止まる
- 全部を別の場所で作り終えてから `build/` と入れ替える。途中で失敗したら前回の生成物が残る。削除・改名した Dot / Story のページは消える
- `cosense_refs` はページ名（project は `nishio`）か `/project/page`。`refs` は http(s) の URL だけをリンクにし、書誌などはそのまま文字で出す
- section の `from` / `to` が Story の `dots` に無い・逆順・ほかの section と重なるときは、場所を示して止まる

テスト（標準ライブラリだけ）:
```
python3 -B -m unittest discover -v
```

## 構成
- `dots.json` — 受理済み Dot の単一フラットプール（pilot: Plurality 35件、暫定で単一ファイル。per-Dot 分割は今後）
- `story-*.json` — Story 定義
- `build.py` — ビルド v0
- `build/` — 生成物（gitignore）
- `archive/prototype-2026-02/` — 2月の旧プロトタイプ（旧スキーマ when/title/sources・blocks）。自己紹介 Dot の**内容の移行元**として保存
