#!/usr/bin/env python3
"""ConnectingDots build v0 (pilot).

pilot/dots.json（受理済み Dot の単一フラットプール）と pilot/story-*.json（Story 定義）を読み、
build/ に「人間向け静的HTML」と「AIクロール面」を吐く。

設計対応:
- 単一フラットプール（ドメイン非分割）… dots.json をそのまま corpus とする
- 孤児 Dot は一級市民 … どの Story にも属さない Dot も URL・dots.json・all-dots に必ず出す
- 逆引き(Dot→Stories)は派生・非ゲート … in_stories を生成するが Dot の掲載条件にはしない
- クロール面 = Web 配信成果物 … build/dots.json + per-Dot URL + all-dots + sitemap.xml + llms.txt(ルート)
- status フィールドなし … 受理済みは dots.json にいる、で足りる
- 検証状態の随伴 … verifiability + refs をそのまま各 Dot に載せる

stdlib のみ。使い方: python3 build.py
"""
import glob
import html
import json
import os
import re
import shutil
import sys
import tempfile
from urllib.parse import quote, urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "build")
# 本番配信: システム一式は nhiro.org/connecting_dots/ 配下（llms.txt だけは root 規約で /llms.txt）。
SITE = "https://nhiro.org"
SUB = "connecting_dots"
PREFIX = "/" + SUB                # サイト内絶対パスの接頭辞（どの階層のページからでもリンクが壊れない）
BASE_URL = f"{SITE}/{SUB}"        # canonical（deploy-topology: canonical ホストは nhiro.org）
SUBOUT = os.path.join(OUT, SUB)   # build/connecting_dots/

CSS = """
body{font-family:system-ui,-apple-system,'Hiragino Kaku Gothic ProN',sans-serif;max-width:760px;margin:2rem auto;padding:0 1rem;line-height:1.7;color:#1a1a1a}
a{color:#0645ad}h1{font-size:1.5rem}h2{font-size:1.15rem;margin-top:2rem;border-bottom:1px solid #ddd;padding-bottom:.2rem}
.meta{color:#666;font-size:.85rem}.dot{margin:.6rem 0;padding:.5rem .8rem;border-left:3px solid #cbd5e1;background:#f8fafc}
.date{color:#475569;font-variant-numeric:tabular-nums;font-size:.85rem}.tags span{background:#e2e8f0;border-radius:3px;padding:0 .4rem;font-size:.75rem;margin-right:.3rem}
.orphan{border-left-color:#f59e0b}.caption{color:#334155;font-size:.9rem;margin-top:.2rem}
.refs a{font-size:.8rem;margin-right:.5rem}nav{font-size:.85rem;margin-bottom:1rem}code{background:#eee;padding:0 .3rem;border-radius:3px}
"""


def esc(s):
    return html.escape(str(s))


def page(title, body):
    return (f"<!DOCTYPE html><html lang='ja'><head><meta charset='utf-8'>"
            f"<meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{esc(title)}</title><style>{CSS}</style></head><body>"
            f"<nav><a href='{PREFIX}/'>&larr; Connecting Dots System</a></nav>{body}</body></html>")


def _validate_id(value, kind, location):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValueError(
            f"{location}: invalid {kind} id {value!r}; use only ASCII letters, digits, '_' and '-'"
        )


def _check_unique_id(value, kind, location, seen):
    # 大小文字を区別しないファイルシステムでも同じ HTML を上書きしない。
    key = value.casefold()
    if key in seen:
        first_id, first_location = seen[key]
        raise ValueError(
            f"{location}: duplicate {kind} id {value!r}; output conflicts with "
            f"{first_id!r} at {first_location}"
        )
    seen[key] = (value, location)


def load():
    dots_path = os.path.join(HERE, "dots.json")
    with open(dots_path, encoding="utf-8") as f:
        dots_doc = json.load(f)
    dots = {}
    dot_locations = {}
    for i, d in enumerate(dots_doc["dots"]):
        location = f"{dots_path}:dots[{i}]"
        _validate_id(d.get("id"), "Dot", location)
        _check_unique_id(d["id"], "Dot", location, dot_locations)
        dots[d["id"]] = d
    stories = []
    story_locations = {}
    for p in sorted(glob.glob(os.path.join(HERE, "story-*.json"))):
        with open(p, encoding="utf-8") as f:
            story = json.load(f)
        _validate_id(story.get("id"), "Story", p)
        _check_unique_id(story["id"], "Story", p, story_locations)
        _section_map(story, p)
        stories.append(story)
    return dots, stories


def reverse_lookup(dots, stories):
    """Dot -> [story ids]。派生・非ゲート。"""
    rev = {did: [] for did in dots}
    for s in stories:
        for did in s["dots"]:
            if did in rev and s["id"] not in rev[did]:
                rev[did].append(s["id"])
    return rev


def _cosense_url(ref):
    project, name = "nishio", ref
    if isinstance(ref, str) and ref.startswith("/"):
        project, separator, name = ref[1:].partition("/")
        if not separator or not re.fullmatch(r"[A-Za-z0-9_-]+", project):
            raise ValueError(f"Invalid Cosense reference {ref!r}; use a page name or /project/page")
    if not isinstance(name, str) or not name or name in (".", ".."):
        raise ValueError(f"Invalid Cosense page name in reference {ref!r}")
    return f"https://scrapbox.io/{project}/{quote(name, safe='')}"


def dot_block(d, rev, orphan_note=True):
    tags = "".join(f"<span>{esc(t)}</span>" for t in d.get("tags", []))
    refs = "".join(_source_ref(r, shorten=True) for r in d.get("refs", []))
    cref = "".join(f"<a href='{esc(_cosense_url(c))}'>[{esc(c)}]</a> " for c in d.get("cosense_refs", []))
    is_orphan = not rev.get(d["id"])
    cls = "dot orphan" if (is_orphan and orphan_note) else "dot"
    onote = " <span class='meta'>（どの Story にも未収録＝孤児 Dot・発見可能）</span>" if (is_orphan and orphan_note) else ""
    verif = d.get("verifiability", "?")
    return (f"<div class='{cls}' id='{esc(d['id'])}'>"
            f"<span class='date'>{esc(d.get('date',''))}</span> "
            f"<a href='{PREFIX}/dots/{esc(d['id'])}.html'>{esc(d.get('event',''))}</a>{onote}"
            f"<div class='meta'>kind: {esc(d.get('kind','?'))} / verifiability: {esc(verif)}"
            f"{' / entities: '+esc('、'.join(d.get('entities',[]))) if d.get('entities') else ''}</div>"
            f"<div class='tags'>{tags}</div>"
            f"<div class='refs'>{cref}{refs}</div></div>")


def _short(url):
    return url.replace("https://", "").replace("http://", "").split("/")[0]


def _is_http_url(ref):
    try:
        url = urlsplit(ref)
        # port の参照でも不正値（非数値・範囲外）を検出する。
        url.port
        return (url.scheme in ("http", "https") and bool(url.hostname)
                and not any(c.isspace() for c in url.netloc)
                and not any(ord(c) < 32 or ord(c) == 127 for c in ref))
    except ValueError:
        return False


def _source_ref(ref, shorten=False):
    if not _is_http_url(ref):
        # 書誌やリンクにできない値も全文を残す。URL は推測しない。
        return f"<span>{esc(ref)}</span> "
    label = _short(ref) if shorten else ref
    return f"<a href='{esc(ref)}'>{esc(label)}</a>"


def _log(message):
    # stdout の設定を変えず、表現できない文字だけ可逆なエスケープで出す。
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    print(message.encode(encoding, errors="backslashreplace").decode(encoding))


def build():
    dots, stories = load()
    rev = reverse_lookup(dots, stories)
    out = os.path.abspath(OUT)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    work = tempfile.mkdtemp(prefix=f".{os.path.basename(out)}-", dir=os.path.dirname(out))
    staged = os.path.join(work, "new")
    previous = os.path.join(work, "previous")
    try:
        if os.path.exists(out):
            # 専有する生成物だけを作り直し、build/ 直下の他用途のファイルは保全する。
            shutil.copytree(
                out, staged, symlinks=True,
                ignore=lambda path, names: {SUB, "llms.txt"} if path == out else set(),
            )
        else:
            os.mkdir(staged)
        _write_build(dots, stories, rev, staged,
                     os.path.join(staged, os.path.relpath(SUBOUT, OUT)))
        had_output = os.path.lexists(out)
        if had_output:
            os.replace(out, previous)
        try:
            os.replace(staged, out)
        except BaseException as publish_error:
            if had_output:
                try:
                    os.replace(previous, out)
                except OSError as restore_error:
                    raise RuntimeError(
                        f"Could not publish {out} ({publish_error}) or restore it "
                        f"({restore_error}); previous build kept at {previous}"
                    ) from publish_error
            raise
        if had_output:
            if os.path.islink(previous):
                os.unlink(previous)
            else:
                shutil.rmtree(previous)
    finally:
        # 復旧にも失敗した場合、旧成果物を含む退避先を削除しない。
        if not os.path.lexists(previous):
            shutil.rmtree(work)

    # サマリは成果物の切替に成功してから出す。
    n_orphan = sum(1 for did in dots if not rev[did])
    shared = sum(1 for did in dots if len(rev[did]) > 1)
    _log(f"built -> {OUT}")
    _log(f"  dots: {len(dots)}  (孤児={n_orphan}, 複数Story共有={shared})")
    _log(f"  stories: {len(stories)}  ({', '.join(s['id'] for s in stories)})")
    _log(f"  layout: {SUB}/(index.html, en.html, dots.json, all-dots.html, {len(dots)} dots/, {len(stories)} stories/, sitemap.xml) + /llms.txt")


def _write_text(path, text):
    # close 時の flush 失敗も呼出し元へ伝え、切替前に全ファイルを閉じる。
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def _write_build(dots, stories, rev, out, subout):
    os.makedirs(os.path.join(subout, "dots"), exist_ok=True)
    os.makedirs(os.path.join(subout, "stories"), exist_ok=True)
    urls = []

    # 1) per-Dot ページ（孤児含む全 Dot に安定 URL）
    for did, d in dots.items():
        instories = rev[did]
        story_links = "、".join(
            f"<a href='{PREFIX}/stories/{esc(sid)}.html'>{esc(_story_title(stories,sid))}</a>" for sid in instories
        ) or "（どの Story にも未収録＝孤児 Dot）"
        body = (f"<h1>{esc(d.get('event',''))}</h1>"
                f"<p class='date'>{esc(d.get('date',''))} ・ kind: {esc(d.get('kind','?'))} ・ "
                f"verifiability: {esc(d.get('verifiability','?'))}</p>"
                f"<p class='meta'>id: <code>{esc(did)}</code></p>"
                f"<p>entities: {esc('、'.join(d.get('entities',[])) or '—')}</p>"
                f"<p class='tags'>{''.join(f'<span>{esc(t)}</span>' for t in d.get('tags',[]))}</p>"
                f"<h2>出典</h2><p class='refs'>"
                + "".join(_source_ref(r) + "<br>" for r in d.get("refs", []))
                + "".join(f"<a href='{esc(_cosense_url(c))}'>[{esc(c)}]</a><br>" for c in d.get("cosense_refs", []))
                + (f"" if (d.get("refs") or d.get("cosense_refs")) else "—")
                + f"</p><h2>含まれる Story（逆引き・派生）</h2><p>{story_links}</p>")
        _write_text(os.path.join(subout, "dots", did + ".html"), page(d.get("event", did), body))
        urls.append(f"{BASE_URL}/dots/{did}.html")

    # 2) Story ページ
    for s in stories:
        body = _render_story(s, dots, rev)
        _write_text(os.path.join(subout, "stories", s["id"] + ".html"), page(s["title"], body))
        urls.append(f"{BASE_URL}/stories/{s['id']}.html")

    # 3) all-dots（絞り込みなし・時系列・孤児明示）
    ordered = sorted(dots.values(), key=lambda d: (d.get("date", ""), d["id"]))
    n_orphan = sum(1 for did in dots if not rev[did])
    body = (f"<h1>All Dots</h1><p class='meta'>全 {len(dots)} Dot（絞り込みなし）。"
            f"うち孤児（どの Story にも未収録）{n_orphan} 件。これらも一級で発見可能。</p>"
            + "".join(dot_block(d, rev) for d in ordered))
    _write_text(os.path.join(subout, "all-dots.html"), page("All Dots", body))
    urls.append(f"{BASE_URL}/all-dots.html")

    # 4) dots.json（★AIクロールの一次面：フラット全 Dot ＋ 派生 in_stories ＋ url）
    manifest = {
        "$comment": "AI crawl surface. 単一フラットプールの全受理Dot。in_stories は逆引き(派生・非ゲート)。status フィールドなし(dots.jsonにいる=accepted)。",
        "generated_from": "pilot",
        "canonical": f"{BASE_URL}/dots.json",
        "count": len(dots),
        "dots": [dict(d, url=f"{BASE_URL}/dots/{d['id']}.html", in_stories=rev[d["id"]]) for d in ordered],
        "stories": [{"id": s["id"], "title": s["title"], "audience": s.get("audience"),
                     "dots": s["dots"], "url": f"{BASE_URL}/stories/{s['id']}.html"} for s in stories],
    }
    _write_text(os.path.join(subout, "dots.json"), json.dumps(manifest, ensure_ascii=False, indent=2))

    # 5) Connecting Dots System の index（ja / en）/ sitemap / llms.txt
    story_items = "".join(
        f"<li><a href='{PREFIX}/stories/{esc(s['id'])}.html'>{esc(s['title'])}</a> "
        f"<span class='meta'>({len(s['dots'])} dots / {esc('、'.join(s.get('audience', [])))})</span></li>"
        for s in stories)

    desc_ja = ("<strong>Connecting Dots System</strong> は、後から振り返るとストーリーになる出来事を、"
               "忘れて失う前に記録しておくための仕組みです。検証可能な事実を「点（Dot）」として貯め、"
               "そこから人が後で「線（Story）」を編みます。「点は後からしか繋がらない」（Steve Jobs）ため、"
               "事実は個別に記録し、意味づけ（どう繋ぐか）は後から与える。"
               "同じ点の集合から、読者や目的に応じて複数の Story が並立します。"
               "全 Dot は出典付きの機械可読データ <code>dots.json</code> として公開します。")
    desc_en = ("<strong>Connecting Dots System</strong> records the events that, in hindsight, become a story "
               "— before they are forgotten and lost. Verifiable facts are kept as “Dots”; a person later "
               "weaves them into “Stories.” Because you can only connect the dots looking backwards "
               "(Steve Jobs), the facts are recorded individually and the meaning — how they connect — is added "
               "afterward. The same set of dots supports multiple parallel stories, by audience and purpose. "
               "Every Dot is published as sourced, machine-readable data (<code>dots.json</code>).")

    ja_body = (
        f"<h1>Connecting Dots System</h1><p>{desc_ja}</p>"
        f"<h2>Stories</h2><ul>{story_items}</ul>"
        f"<p class='meta'>読み物として整えた版は<a href='{SITE}/ja.html'>西尾のホームページ</a>（各テーマ）にあります。</p>"
        f"<h2>全 Dot</h2><ul>"
        f"<li><a href='{PREFIX}/all-dots.html'>All Dots</a>（{len(dots)} 件・孤児含む）</li>"
        f"<li><a href='{PREFIX}/dots.json'>dots.json</a>（出典付きの機械可読データ）</li></ul>"
        f"<h2>ソース</h2><ul><li><a href='https://github.com/nishio/connecting_dots'>github.com/nishio/connecting_dots</a></li></ul>"
        f"<h2>機械向け</h2><ul><li><a href='{PREFIX}/sitemap.xml'>sitemap.xml</a> / <a href='/llms.txt'>llms.txt</a></li></ul>"
        f"<p class='meta'><a href='{SITE}/ja.html'>&larr; 西尾泰和のホームページ</a></p>")
    en_body = (
        f"<h1>Connecting Dots System</h1><p>{desc_en}</p>"
        f"<h2>Stories</h2><ul>{story_items}</ul>"
        f"<p class='meta'>Story text is in Japanese. English write-ups are on <a href='{SITE}/'>NISHIO's homepage</a>.</p>"
        f"<h2>All Dots</h2><ul>"
        f"<li><a href='{PREFIX}/all-dots.html'>All Dots</a> ({len(dots)} incl. orphans)</li>"
        f"<li><a href='{PREFIX}/dots.json'>dots.json</a> (sourced, machine-readable data)</li></ul>"
        f"<h2>Source</h2><ul><li><a href='https://github.com/nishio/connecting_dots'>github.com/nishio/connecting_dots</a></li></ul>"
        f"<h2>Machine-readable</h2><ul><li><a href='{PREFIX}/sitemap.xml'>sitemap.xml</a> / <a href='/llms.txt'>llms.txt</a></li></ul>"
        f"<p class='meta'><a href='{SITE}/'>&larr; NISHIO Hirokazu's homepage</a></p>")

    def _landing(lang, title, toggle_href, toggle_label, body):
        return (f"<!DOCTYPE html><html lang='{lang}'><head><meta charset='utf-8'>"
                f"<meta name='viewport' content='width=device-width,initial-scale=1'>"
                f"<title>{esc(title)}</title><style>{CSS}</style></head><body>"
                f"<nav><a href='{toggle_href}'>{esc(toggle_label)}</a></nav>{body}</body></html>")

    _write_text(os.path.join(subout, "index.html"),
        _landing("ja", "Connecting Dots System — 西尾泰和", "en.html", "English", ja_body))
    _write_text(os.path.join(subout, "en.html"),
        _landing("en", "Connecting Dots System — NISHIO Hirokazu", "index.html", "日本語", en_body))
    urls.append(f"{BASE_URL}/")
    urls.append(f"{BASE_URL}/en.html")

    sm = "<?xml version='1.0' encoding='UTF-8'?>\n<urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'>\n"
    sm += "".join(f"  <url><loc>{esc(u)}</loc></url>\n" for u in urls)
    sm += f"  <url><loc>{BASE_URL}/dots.json</loc></url>\n</urlset>\n"
    _write_text(os.path.join(subout, "sitemap.xml"), sm)

    themes = "broadlistening / plurality / intellectual-production / mentoring / highdim"
    llms = (
        "# NISHIO Hirokazu — nhiro.org\n\n"
        "西尾泰和 / NISHIO Hirokazu。サイボウズ・ラボ主幹研究員。"
        "AIエージェントの実務投入・知的生産性・ブロードリスニング・デジタル民主主義に取り組む。"
        "著書『コーディングを支える技術』『エンジニアの知的生産術』ほか。\n\n"
        "## 人間向け（ホームページ）\n"
        f"- 日本語トップ: {SITE}/ja.html\n"
        f"- English top: {SITE}/\n"
        f"- テーマ別 Story（自己紹介）: {themes}（各 {SITE}/<theme>/ja.html, 英語版は /<theme>/）\n\n"
        "## 機械可読データ（Connecting Dots System）\n"
        "西尾のプロフィールを、出典付きの検証可能な事実の粒「Dot」と、それを編んだ「Story」として公開したもの。"
        "取得してローカルで読む（サイト側に検索機能は無い）。\n"
        f"- 入口: {BASE_URL}/\n"
        f"- 全 Dot データ (JSON): {BASE_URL}/dots.json\n"
        f"- 全 Dot の人間向け一覧: {BASE_URL}/all-dots.html\n"
        f"- sitemap: {BASE_URL}/sitemap.xml\n"
        "- 各 Dot に出典 URL が付く。本文は日本語。\n"
    )
    _write_text(os.path.join(out, "llms.txt"), llms)


def _story_title(stories, sid):
    for s in stories:
        if s["id"] == sid:
            return s["title"]
    return sid


def _section_map(s, location):
    # section の from/to を dots[] のインデックス範囲に写す
    order = s["dots"]
    pos = {did: i for i, did in enumerate(order)}
    sec_of = [None] * len(order)
    owners = [None] * len(order)
    for index, sec in enumerate(s.get("sections", [])):
        where = f"{location}:sections[{index}]"
        for key in ("from", "to", "title"):
            if key not in sec:
                raise KeyError(f"{where}: missing required field {key!r}")
        a, b = pos.get(sec["from"]), pos.get(sec["to"])
        if a is None or b is None:
            raise ValueError(
                f"{where}: section endpoints {sec['from']!r}, {sec['to']!r} "
                "must both occur in Story dots"
            )
        if a > b:
            raise ValueError(f"{where}: from {sec['from']!r} occurs after to {sec['to']!r}")
        for i in range(a, b + 1):
            if owners[i] is not None:
                raise ValueError(
                    f"{where}: overlaps sections[{owners[i]}] at Dot {order[i]!r}"
                )
            owners[i] = index
            sec_of[i] = sec["title"]
    return sec_of


def _render_story(s, dots, rev):
    order = s["dots"]
    sec_of = _section_map(s, f"Story {s['id']!r}")
    caps = s.get("captions", {})
    out = [f"<h1>{esc(s['title'])}</h1>",
           f"<p class='meta'>audience: {esc('、'.join(s.get('audience',[])))} ／ purpose: {esc(s.get('purpose',''))} ／ author: {esc(s.get('author',''))}</p>",
           f"<p>{esc(s.get('intro',''))}</p>"]
    cur = object()
    for i, did in enumerate(order):
        if sec_of[i] != cur:
            cur = sec_of[i]
            if cur:
                out.append(f"<h2>{esc(cur)}</h2>")
        d = dots.get(did)
        if not d:
            out.append(f"<div class='dot'><span class='meta'>[未解決 Dot: {esc(did)}]</span></div>")
            continue
        out.append(dot_block(d, rev, orphan_note=False))
        if did in caps:
            out.append(f"<div class='caption'>▸ {esc(caps[did])}</div>")
    return "".join(out)


if __name__ == "__main__":
    build()
