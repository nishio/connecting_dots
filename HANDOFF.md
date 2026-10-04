# ConnectingDots — 引き継ぎ文書（2026-08-01 更新）

新しいコンテキストで作業を再開するための現在地メモ。設計の正典は別リポジトリ
`/Users/nishio/connecting-dot-design`（LLM Wiki、非git）。本 repo は実装（git）。

## 現在地（TL;DR）
- **★第三者認定・所属の Dot 化＋CV View（2026-10-05、未デプロイ）**: history-ja「受賞・資格など」節と学振などの所属を移行し、成蹊大学（聴講 2018-04／寄付講座登壇 2019-11-14）も追加して計 **97 Dot / 8 Story**。kind に `award`/`credential` を追加（スーパークリエータ・博士・MOT を credential に再分類）。新 Story `story-cv.json`（学歴・学位／所属・職歴／資格・認定／受賞）。設計: connecting-dot-design `decisions/third-party-attestation-and-cv-view.md`。**デプロイは西尾の判断待ち**（再配信手順どおり、llms.txt は自セクションのみ更新）。
- 設計は closed。`build.py` v0 が end-to-end で動作。
- **★自己紹介 Dot の本移行 完了**（2026-08-01）。5 facet Story すべて Dot 化・Story 化済み: **highdim**(7)／**mentoring**(14)／**intellectual-production**(9)／**broadlistening**(8)／**plurality**(新規0=全再利用)。＋素経歴の孤児 Dot 3件。現在 **76 Dot / 7 Story**（facet 5本＋既存 Plurality 運用史 2本）、build 動作確認済み。やり方は下記「移行プレイブック」。
- **フラットプールの実効**: テーマ間 Dot 共有 13件。plurality-facet は**新規 Dot ゼロ**で、既存 Dot 7件を『西尾個人の関与』という別 View（別 caption）で再編集しただけ＝flatness-is-view-resolution / relationships-as-edits の実証。Story A/C が『プロジェクト運用史 View』なら plurality-facet は『個人関与史 View』。
- **Story の dots[] 配列順が描画順＝セクション境界**（build の `_render_story` は from/to を配列 index に写す）。共有 Dot を挿入したら**時系列を崩さない位置に**置くこと（崩すとセクション間で無所属 Dot が浮く）。
- **孤児 Dot 4件**: `2022-08-17-rxc-unconference`（既存）／`2003-super-creator-certification`／`1981-07-23-nishio-born`／`2014-09-mot-degree`／`2014-09-pyconjp-keynote`。どの Story にも属さないが一級で発見可能（orphan-dot-discovery）。
- **ボードゲーム/ガジェット系 Dot 3件追加**（2026-08-01、西尾指定のCosenseソースから）: パスタロジック発売(2020-11)／01VERSE発売(2023-05-12, リメイク)／MUROTO(2010-05, 久池井淳と)。全て孤児（孤児計8件）。現在 **83 Dot / 7 Story**。
- **公開レビューで Dot を追加/精緻化**（2026-08-01、西尾と対話）。80 Dot 時点。追加: WEB+DB PRESS Vol.60特集(Matz共著)／続・エンジニアの学び方／視点を変えてみよう／Sustainable Brands Tokyo 2026／OSSクエスト(制作関与)。削除: LENCHI(重要度低)。帰属・日付・因果の誤りを多数修正（下記「公開レビューの確定事項」）。
- **✅ 外向き公開 実施済み**（下記「外向きステップ」）: GitHub public repo ＋ `https://nhiro.org/dots.json` ライブ。
- **✅ ランディング命名・URL整理 解決済み（2026-08-01）**: landing を **Connecting Dots System の index** に再定義（西尾個人HP=ja.html とは役割分離、システム自身の入口）。crawl 面一式を **`nhiro.org/connecting_dots/` 配下**へ移設（旧ルート直下 `dots.html`/`dots.json`/`all-dots.html`/`sitemap.xml`/`dots/`/`stories/` は撤去＝404）。入口 `/connecting_dots/`(index.html, ja) ＋ `/connecting_dots/en.html`(en, **index のみ英語化・Dot/Story 本文は日本語のまま**)。内部リンクはサイト内絶対パス（`/connecting_dots/...` と `/llms.txt`）。**ja.html トップに crawl 面への入口リンクは付けない**（機械は `/llms.txt`・sitemap から到達）。旧 Q21(案A/B) は問題ごと消滅。**記録の動機**（忘却で点を失う前に記録）を connecting-dots.md に file back 済み。
- **プロセス教訓（西尾フィードバック）**: 複数ファイルをまとめて書き換える前に「何をどう変えるか」を**先に列挙して合意**を取ってから着手する。コンテキスト逼迫時ほど焦って書き換えすぎない。

## 移行プレイブック（highdim で確立、以降のテーマもこれで）
1. **atomize** — facet Story の `<li>` と旧プロトタイプ Dot（`archive/prototype-2026-02/data/dots/`）を atomic fact に分解。判定「同じ atomic イベントか別の事実か」。**credential（学位・認定）は研究とは別 fact に分割**（cf. 24歳博士）。
2. **fact-check** — 一次ソースは西尾自身の `/Users/nishio/entrypoint/docs/history-ja.html`（年表＋発表歴の一次リスト）。facet Story の文言を鵜呑みにしない（繋ぎ目の焼き込み誤りを探す）。
3. **Dot化** — 新スキーマ（0.1-pilot）で dots.json の単一フラットプールへ追記。共有 Dot は1 Dot＋Story別 caption に畳む。`story-<theme>.json` を作り `python3 build.py` で確認。
- **属性の注意**: 過剰帰属を避ける（例: Talk to the City は nishio 作でなく「用いた実験」、kouchou-ai は dd2030 の一員として開発参加）。cf. IGF京都の教訓。
- **孤児 OK**: どの Story にも属さない Dot（例: スーパークリエータ認定）はフラットプールに置いたままで一級市民（orphan-dot-discovery）。

## リポジトリ / 置き場所
- **`/Users/nishio/connecting_dots/`（本 repo, git）** = 実装＝中央ストア。`build.py` / `dots.json`（Plurality pilot 35件）/ `story-*.json` 2本 / `archive/prototype-2026-02/`（2月の旧プロトタイプ＝自己紹介 Dot の移行元）。`build/` は生成物（gitignore）。
- **`/Users/nishio/connecting-dot-design/`（非git）** = 設計 wiki。`wiki/{concepts,decisions,architecture,use-cases}/` ＋ `open-questions.md` ＋ `overview.md` ＋ `log.md`。全ての設計決定はここに file back 済み。
- **`/Users/nishio/entrypoint/`（git, nhiro.org / GitHub Pages）** = deploy 先。`docs/{broadlistening,plurality,intellectual-production,mentoring,highdim}/` に手書き facet Story 5本（＝最初の自己紹介 Story、移行の見本）。

## 確定した設計決定（connecting-dot-design/wiki/ 参照）
- **flatness-is-view-resolution** — ストアは AI 向けで忠実・自由・フラットでよい。人間が要求する「平坦で理解可能な形」は render 時に View が一つの高度にコミットして与える。**Dot と Story は固定層でなく相対的な役**、Dot粒度は出力の高度が決める。
- **単一フラットプール** — 自己紹介 Dot と Plurality 史 Dot をドメインで分けず1プール。ドメインは `tags`／Story 所属で回収。可視性（public/private）だけは分ける。
- **orphan-dot-discovery** — どの Story にも属さない孤児 Dot も一級市民で AI 発見可能に。発見インデックスは Story でなく **Dot コーパス `dots.json`** に張る。クロール面＝**Web 配信された静的成果物**。**配置（2026-08-01 確定）**: 一式は `nhiro.org/connecting_dots/` 配下（`dots.json`＋per-Dot URL＋`all-dots.html`＋`sitemap.xml`＋入口 index.html/en.html）、**`llms.txt` のみ root（`/llms.txt`）**で配下を指す。**canonical は nhiro.org/connecting_dots/dots.json**（deploy-topology の「canonical ホスト=nhiro.org」はサイト指定でパス移設と整合）。クライアント検索は作らない（AI が dots.json を取得してローカルで読む）。
- **status フィールドは持たない** — 候補=別ファイル `candidates/*.jsonl`（Q18 分離スタイル）、受理=`dots.json`。区別は location。昇格＝ファイル間移動。
- **deploy-topology** — ソースは中央（本 repo）、View は宛先別 federated（自己紹介→nhiro.org / Plurality 史→dd2030）。entrypoint(nhiro.org) は自己紹介 View の配信先＋クロール面ホスト。
- **story-joints-hide-claims** — Story の繋ぎ目（命名・因果・帰属）は解釈に見えて検証可能な事実主張を紛れ込ませる。全 Dot が真でも繋ぎ目が偽なら Story は偽。→ 繋ぎ目は一次ソースで検証。
- **relationships-as-edits** — Dot 間の関係はデータ化せず Story の編集（並び＋caption）で表す。

## スキーマ（pilot 0.1、新フィールド不要で確定）
**Dot**: `id(YYYY-MM-DD-slug) / date(ISO8601, interval "from/to"可, open "2016/.."可) / event(自己完結の1行=事実) / kind(meeting|act|release|decision|publication|education|research) / entities[] / tags[] / refs[] / cosense_refs[] / verifiability(external|internal-only)`。任意: `notes`, `parent_id`(container索引, Q14)。**status は持たない**。
**Story**: `id / title / language / audience[] / purpose / author / intro / dots[](id配列) / captions{id:文} / sections[{title,from,to}]`。

## build.py v0（動作確認済み）
`python3 build.py` で `dots.json`+`story-*.json` → `build/` に人間向けHTML（Story/all-dots/per-Dot）＋クロール面（dots.json/sitemap.xml/llms.txt）。孤児・共有 Dot を検出し逆引き（派生・非ゲート）を生成。canonical=nhiro.org。**次の拡張候補**: `dots/*.json` per-Dot ファイル分割（git 差分性）、タグ絞り込みView。

## 次の作業：自己紹介 Dot の本移行（atomize + fact-check）
**作業定義**（この順で）:
1. **atomize** — facet Story の `<li>` や旧 Dot を atomic fact に分解。`<li>` はしばしば複数 fact の束（例「未踏ジュニア コファウンダー・メンター」＝設立＋継続メンターの2 fact）。
2. **fact-check** — 各 fact と**順序・因果**を一次ソース（or 西尾）で検証。**Set B（facet Story）の文言を鵜呑みにしない**（下記の通り誤りが焼き込まれている）。
3. **Dot 化** — 新スキーマで `dots/` へ。共有イベントは1 Dot＋Story 別 caption。

**畳む vs 分割の判定基準（検証で確立）**:
> 1 Dot＋caption に畳めるのは、全 Story の角度が**同じ atomic イベント**を指すときだけ。角度が**別の事実**を指すなら分割（Q14, container＋sub-dot, `parent_id` は任意索引）。
> 診断: 「その枠の違いは同じ事実の解釈・強調か、別の事実か」。別事実を caption に入れ始めたら分割のサイン。

**検証済みの例**:
- word2vec本(2014) → 畳める（profile / intellectual-production / highdim が同じ刊行を指す）
- 未踏理事 → **3分割**（一般社団法人未踏 理事2015-2025 / 未踏ジュニア設立2016 / 未踏ジュニア メンター2016-継続）
- 24歳博士 → **分割**（学位 credential 2006 vs 球面SOM研究2004-2006 は別事実。mentoring の「後輩指導」も別 fact）

**移行元データ**:
- Set A: `archive/prototype-2026-02/data/dots/`（25 Dot、うち profile タグ約15、旧スキーマ `when/title/summary/sources`）
- Set B: nhiro.org の5 facet Story（`/Users/nishio/entrypoint/docs/<theme>/ja.html` の実践の記録リスト、約40件、内容は豊富だが**文言に誤り有り**）
- Set B ⊋ Set A（B が30件ほど多い＝人材育成の縦糸・道具・高次元スレッド等を発見）。移行は B を主軸に A 固有の素経歴を足す。

## 今セッションで見つけ潰した誤り（story-joints-hide-claims の実証3件）
Set B の文言には**繋ぎ目の捏造**が焼き込まれている。移行時に必ず再検証すること:
1. **ReGroup 命名**＝「grouping プロジェクトの再始動」(iPad+Pencil契機)。「分類への批判」ではない（私の推測誤り）。
2. **国連IGF京都(2023)**＝Audrey Tang が Talk to the City を紹介した場。西尾の実践ではない（過剰帰属、修正済み）。
3. **highdim の博士期**＝正しくは 未踏ユース(ゲノム配列可視化,2002)→スーパークリエータ認定(2003)→修士進学(2003)→球面SOM(遺伝子発現)可視化研究(2004-2006)。ゲノム配列可視化と SOM遺伝子発現可視化は**別の研究**。逆因果と混同を nhiro.org highdim Story で修正・デプロイ済み（2026-08-01, commit あり）。

## 副産物（このセッションで完了・出荷済み、移行の素材になる）
- nhiro.org の facet Story 5本（broadlistening/plurality/intellectual-production/mentoring/highdim）＝自己紹介 Story の手書き版。相互リンク済み。
- Scrapbox `考えを整理するツールの系譜`（Grouping→ReGroup→Movidea→Kozaneba）Story。`Grouping`/`Movidea` ページ新設、`Regroup` に系譜行。
- Claude メモリ: `thought-tool-lineage.md`（系譜）。

## 未決（connecting-dot-design/wiki/open-questions.md）
- 解決済: Q3(Inbox=candidates/*.jsonl) / Q5(all-dots) / Q11(deploy federated) / Q13+Q14(畳む vs 分割ルール) / Q18(分離スタイル・status不要)。
- 未決: Q6(ビルドツール選定・現状 Python stdlib で足りている) / Q7(AI候補抽出フロー) / Q15(Story の entry_points/call_to_action) / Q16(prototype-first の重み付け)。

## 外向きステップ
- ✅ **GitHub remote 作成 + push 済み**: https://github.com/nishio/connecting_dots （public, origin/main）。
- ✅ **nhiro.org 実公開 済み（2026-08-01）**: 入口 `https://nhiro.org/connecting_dots/`（index.html, ja）＋ `/connecting_dots/en.html`（en）。`/connecting_dots/dots.json`（HTTP 200, 83 Dot）・per-Dot `/connecting_dots/dots/<id>.html`・Story `/connecting_dots/stories/<id>.html`・`/connecting_dots/all-dots.html`・`/connecting_dots/sitemap.xml`、および root `/llms.txt` を配信。旧ルート直下配置（`/dots.html` 等）は撤去済み＝404。
- ⬜ **未実施（任意）**: `dots/*.json` per-Dot ソース分割（git 差分性向上）／英語データ翻訳（Dot/Story 本文、保存形式の設計判断が要る）。現状ソースは単一 `dots.json`。

### 再配信手順（dots.json / story を編集したら）
```
cd /Users/nishio/connecting_dots
rm -rf build && python3 build.py            # ★buildは掃除して作り直す(削除/改名Dotのstale HTML除去)
D=/Users/nishio/entrypoint/docs
rm -rf $D/connecting_dots
cp -r build/connecting_dots $D/connecting_dots   # システム一式は /connecting_dots/ 配下（CD専有・上書き可）
# ★ llms.txt は root の【サイト共有ファイル】。cp で丸ごと上書きしない（他プロジェクトの記述を消す）。
#   現行 $D/llms.txt を開き、Connecting Dots セクションだけ build/llms.txt に合わせて手で更新し、
#   西尾の識別・他プロジェクトの記述は保全する。cf. memory shared-llms-txt-no-clobber / Q22。
git -C /Users/nishio/connecting_dots commit -am "..." && git -C /Users/nishio/connecting_dots push
git -C /Users/nishio/entrypoint add docs && git -C /Users/nishio/entrypoint commit -m "redeploy dots" && git -C /Users/nishio/entrypoint push
```
- **公開 dots.json の notes は公開適合**（誤り叙述・内部設計ジャーゴンを入れない。正しい事実＋出典で書く）。人間向け View(HTML) は notes を表示しないが、生 JSON は公開取得可能。
