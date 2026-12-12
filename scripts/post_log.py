#!/usr/bin/env python3
"""抖音多图外网素材雷达与复盘日志工具。

支持功能：
  1. add       记录新发布作品数据（自动校验并向后兼容旧版 CSV）
  2. update    覆盖更新已有作品的 24h/72h/7d 最新互动数据（避免重复条目）
  3. report    按类型输出各维度中位数、占比与近两周配比偏离提醒
  4. status    供 Muse 每次推 Feed 前一键查看近期欠配类别与去重台账
  5. seen-add  将已推送的 Feed 主题与一手 URL 写入去重台账
  6. seen-check 检查某项目/关键词/URL 是否已推过或已发布

示例：
  post_log.py status
  post_log.py seen-add --type A --topic "某开源格式转换工具" --url "https://github.com/..."
  post_log.py add --title "标题" --type A --plays 400 --likes 30 --collects 12 --comments 3 --shares 2 --followers 2 --score 8 --hook 反常识
  post_log.py update --title "标题" --plays 3200 --likes 210 --collects 160 --comments 18 --shares 24 --followers 19
  post_log.py report --last 14

类型：A=大众痛点工具/开源(收藏引擎 40%)  B=跨学科硬概念/实验(赞评引擎 30%)  C=前沿事件/时代切面(破圈引擎 30%)
默认发布日志：~/workspace/douyin-content/post-log.csv
默认去重台账：与发布日志同目录下的 feed-seen.csv
"""
import argparse
import csv
import os
import statistics as st
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta

POST_FIELDS = [
    "id", "date", "title", "type",
    "plays", "likes", "collects", "comments", "shares", "followers",
    "score", "hook", "url", "updated_at",
]
INT_FIELDS = ["plays", "likes", "collects", "comments", "shares", "followers"]
SEEN_FIELDS = ["date", "type", "topic", "url", "note"]

TARGET_RATIO = {"A": 0.40, "B": 0.30, "C": 0.30}
TYPE_FOCUS = {
    "A": "看收藏中位与藏赞比",
    "B": "看点赞中位与评赞比",
    "C": "看转发中位、转赞比与涨粉中位",
}

DEFAULT_LOG = "~/workspace/douyin-content/post-log.csv"


def resolve_path(path):
    return os.path.abspath(os.path.expanduser(path))


def default_seen_path(log_path):
    return os.path.join(os.path.dirname(resolve_path(log_path)), "feed-seen.csv")


def ensure_parent_dir(path):
    parent = os.path.dirname(resolve_path(path))
    if parent:
        os.makedirs(parent, exist_ok=True)


def normalize_type(val):
    t = (val or "").strip().upper()
    if t not in {"A", "B", "C"}:
        sys.exit("错误: --type 必须是 A、B 或 C")
    return t


def parse_iso_date(val, label="--date"):
    if not val:
        return date.today().isoformat()
    try:
        return date.fromisoformat(val.strip()).isoformat()
    except ValueError:
        sys.exit(f"错误: {label} 必须是 YYYY-MM-DD 格式，收到: {val}")


def validate_non_negative(val, name):
    if val is not None and val < 0:
        sys.exit(f"错误: --{name} 不能为负数，收到: {val}")


def to_int(val):
    try:
        return int(val)
    except (TypeError, ValueError):
        return 0


def load_posts(path):
    full = resolve_path(path)
    if not os.path.exists(full):
        return [], False
    with open(full, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []
        needs_upgrade = fieldnames != POST_FIELDS
        rows = []
        for idx, raw in enumerate(reader, start=1):
            row = {k: (raw.get(k) or "").strip() for k in POST_FIELDS}
            if not row["id"]:
                row["id"] = str(idx)
            row["type"] = row["type"].upper()
            rows.append(row)
        return rows, needs_upgrade


def save_posts(path, rows):
    full = resolve_path(path)
    ensure_parent_dir(full)
    with open(full, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=POST_FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in POST_FIELDS})


def load_seen(path):
    full = resolve_path(path)
    if not os.path.exists(full):
        return []
    with open(full, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return [{k: (r.get(k) or "").strip() for k in SEEN_FIELDS} for r in reader]


def append_seen(path, entry):
    full = resolve_path(path)
    ensure_parent_dir(full)
    exists = os.path.exists(full)
    with open(full, "a", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=SEEN_FIELDS)
        if not exists:
            w.writeheader()
        w.writerow(entry)


def next_id(rows):
    nums = [to_int(r.get("id")) for r in rows]
    return str((max(nums) if nums else 0) + 1)


def med(vals, digits=1):
    if not vals:
        return "-"
    m = st.median(vals)
    if digits == 0:
        return f"{m:.0f}"
    return f"{round(m, digits)}"


def ratio_med(group, num_key, den_key="likes"):
    vals = [r[num_key] / r[den_key] for r in group if r[den_key] > 0]
    return med(vals, digits=3)


def cmd_add(a):
    t = normalize_type(a.type)
    d = parse_iso_date(a.date)
    for k in INT_FIELDS:
        validate_non_negative(getattr(a, k), k)
    if a.score is not None and not (0 <= a.score <= 10):
        sys.exit("错误: --score 必须在 0 到 10 之间")

    rows, _ = load_posts(a.log)
    if not a.force:
        for r in rows:
            if r["title"] == a.title.strip() and r["date"] == d:
                sys.exit(
                    f"提示: 日志中已存在同日同标题作品 (id={r['id']})。"
                    "若要更新互动数据请用 update 命令，或加 --force 强制新增。"
                )

    new_row = {
        "id": next_id(rows),
        "date": d,
        "title": a.title.strip(),
        "type": t,
        "plays": str(a.plays),
        "likes": str(a.likes),
        "collects": str(a.collects),
        "comments": str(a.comments),
        "shares": str(a.shares),
        "followers": str(a.followers),
        "score": "" if a.score is None else str(a.score),
        "hook": (a.hook or "").strip(),
        "url": (a.url or "").strip(),
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    rows.append(new_row)
    save_posts(a.log, rows)
    print(f"已记录 [id={new_row['id']}][{t}] {new_row['title']} -> {resolve_path(a.log)}")


def cmd_update(a):
    if not a.id and not a.title:
        sys.exit("错误: update 必须指定 --id 或 --title")
    for k in INT_FIELDS:
        validate_non_negative(getattr(a, k), k)
    if a.type is not None:
        a.type = normalize_type(a.type)
    if a.score is not None and not (0 <= a.score <= 10):
        sys.exit("错误: --score 必须在 0 到 10 之间")

    rows, _ = load_posts(a.log)
    if not rows:
        sys.exit(f"日志为空或不存在: {resolve_path(a.log)}")

    matches = []
    for r in rows:
        if a.id and r["id"] == str(a.id):
            matches.append(r)
        elif not a.id and a.title and r["title"] == a.title.strip():
            matches.append(r)

    if not matches:
        sys.exit("未找到匹配作品，请检查 --id 或 --title。")
    if len(matches) > 1:
        ids = ", ".join(m["id"] for m in matches)
        sys.exit(f"找到多条同标题作品 (id={ids})，请改用 --id 精确指定。")

    target = matches[0]
    for k in INT_FIELDS:
        val = getattr(a, k)
        if val is not None:
            target[k] = str(val)
    if a.type is not None:
        target["type"] = a.type
    if a.score is not None:
        target["score"] = str(a.score)
    if a.hook is not None:
        target["hook"] = a.hook.strip()
    if a.url is not None:
        target["url"] = a.url.strip()
    target["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")

    save_posts(a.log, rows)
    print(f"已更新 [id={target['id']}][{target['type']}] {target['title']} -> {resolve_path(a.log)}")


def filter_by_window(rows, last_n=None, days=None):
    out = rows
    if days is not None:
        cutoff = (date.today() - timedelta(days=days)).isoformat()
        out = [r for r in out if (r["date"] or "") >= cutoff]
    if last_n is not None and last_n > 0:
        out = out[-last_n:]
    return out


def compute_weekly_drift(rows):
    """检查最近两周（近7天 与 8-14天前）的配比偏离。"""
    today = date.today()
    w1_start = (today - timedelta(days=6)).isoformat()
    w2_start = (today - timedelta(days=13)).isoformat()
    w1 = [r for r in rows if r["date"] >= w1_start]
    w2 = [r for r in rows if w2_start <= r["date"] < w1_start]
    return w1, w2


def format_mix(group):
    n = len(group)
    if n == 0:
        return "无发布"
    parts = []
    for t in "ABC":
        cnt = sum(1 for r in group if r["type"] == t)
        parts.append(f"{t}:{cnt}({cnt / n * 100:.0f}%)")
    return " / ".join(parts)


def suggest_priority(rows_14d):
    n = len(rows_14d)
    if n == 0:
        return "暂无近 14 天发布记录，按默认目标配比推 Feed：A 40% / B 30% / C 30%。"
    gaps = []
    for t in "ABC":
        cnt = sum(1 for r in rows_14d if r["type"] == t)
        actual = cnt / n
        gap = TARGET_RATIO[t] - actual
        gaps.append((gap, t, cnt, actual))
    gaps.sort(reverse=True)
    under = [f"{t}类(当前{actual * 100:.0f}%,目标{TARGET_RATIO[t] * 100:.0f}%)"
             for gap, t, _, actual in gaps if gap >= 0.08]
    if under:
        return "近 14 天欠配提醒，本次 Feed 建议优先补足：" + "、".join(under)
    return "近 14 天配比基本均衡，维持 A 40% / B 30% / C 30% 选料。"


def cmd_report(a):
    raw_rows, _ = load_posts(a.log)
    if not raw_rows:
        sys.exit(f"日志为空或不存在: {resolve_path(a.log)}")

    selected = filter_by_window(raw_rows, last_n=a.last, days=a.days)
    if not selected:
        sys.exit("指定筛选窗口内没有发布记录。")

    parsed = []
    for r in selected:
        item = dict(r)
        for k in INT_FIELDS:
            item[k] = to_int(r[k])
        parsed.append(item)

    groups = defaultdict(list)
    for r in parsed:
        groups[r["type"]].append(r)

    total = len(parsed)
    scope = f"最近 {a.last} 条" if a.last else (f"近 {a.days} 天" if a.days else "全量")
    print(f"=== 抖音多图复盘报告（{scope}，共 {total} 条；调配比只看中位数）===")
    print(f"当前配比: {format_mix(parsed)}  | 目标: A:40% / B:30% / C:30%")

    for t in "ABC":
        g = groups.get(t, [])
        if not g:
            print(f"  [{t}类] 0 条（{TYPE_FOCUS[t]}）")
            continue
        pct = len(g) / total * 100
        print(
            f"  [{t}类] {len(g)} 条({pct:.0f}%) | 播中位 {med([r['plays'] for r in g], 0)}"
            f" | 赞中位 {med([r['likes'] for r in g], 0)}"
            f" | 藏中位 {med([r['collects'] for r in g], 0)}"
            f" | 藏赞比 {ratio_med(g, 'collects')}"
            f" | 评赞比 {ratio_med(g, 'comments')}"
            f" | 转赞比 {ratio_med(g, 'shares')}"
            f" | 涨粉中位 {med([r['followers'] for r in g], 1)}"
            f"  <{TYPE_FOCUS[t]}>"
        )

    w1, w2 = compute_weekly_drift(raw_rows)
    print(f"\n近两周配比趋势：上周(8-14天前) [{format_mix(w2)}] -> 本周(近7天) [{format_mix(w1)}]")
    print(suggest_priority(w1 + w2))
    if len(raw_rows) < 14:
        print(f"提示: 累计发布 {len(raw_rows)} 条，还差 {14 - len(raw_rows)} 条满 14 条再做正式配比调整。")


def cmd_status(a):
    posts, _ = load_posts(a.log)
    seen_path = a.seen or default_seen_path(a.log)
    seen = load_seen(seen_path)

    print("=== Muse Feed 巡航前状态简报 ===")
    if posts:
        w1, w2 = compute_weekly_drift(posts)
        print(f"累计已发: {len(posts)} 条 | 本周(近7天): {format_mix(w1)} | 上周(8-14天前): {format_mix(w2)}")
        print(suggest_priority(w1 + w2))
        print(f"\n最近已发布选题（最多 {a.limit} 条，避免重复推）：")
        for r in posts[-a.limit:]:
            url_part = f" | {r['url']}" if r["url"] else ""
            print(f"  - [{r['date']}][{r['type']}] {r['title']}{url_part}")
    else:
        print("累计已发: 0 条 | 建议按默认目标配比推 Feed：A 40% / B 30% / C 30%。")

    if seen:
        print(f"\n近期已推送 Feed 去重台账（最多 {a.limit} 条）：")
        for s in seen[-a.limit:]:
            url_part = f" | {s['url']}" if s["url"] else ""
            note_part = f" ({s['note']})" if s["note"] else ""
            print(f"  - [{s['date']}][{s['type']}] {s['topic']}{url_part}{note_part}")
    else:
        print("\n近期已推送 Feed 去重台账: 空")


def cmd_seen_add(a):
    t = normalize_type(a.type)
    d = parse_iso_date(a.date)
    seen_path = a.seen or default_seen_path(a.log)
    entry = {
        "date": d,
        "type": t,
        "topic": a.topic.strip(),
        "url": (a.url or "").strip(),
        "note": (a.note or "").strip(),
    }
    append_seen(seen_path, entry)
    print(f"已写入去重台账: [{t}] {entry['topic']} -> {resolve_path(seen_path)}")


def cmd_seen_check(a):
    q = a.query.strip().lower()
    posts, _ = load_posts(a.log)
    seen_path = a.seen or default_seen_path(a.log)
    seen = load_seen(seen_path)

    hits_post = [
        r for r in posts
        if q in r["title"].lower() or (r["url"] and q in r["url"].lower())
    ]
    hits_seen = [
        s for s in seen
        if q in s["topic"].lower() or (s["url"] and q in s["url"].lower())
    ]
    if not hits_post and not hits_seen:
        print(f"未命中历史记录，可推送：{a.query}")
        return
    print(f"命中历史记录（谨慎避免重复推送）：{a.query}")
    for r in hits_post:
        print(f"  [已发布 {r['date']}][{r['type']}] {r['title']} {r['url']}")
    for s in hits_seen:
        print(f"  [已推Feed {s['date']}][{s['type']}] {s['topic']} {s['url']}")


def build_parser():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    pa = sub.add_parser("add", help="新增发布数据记录")
    pa.add_argument("--title", required=True)
    pa.add_argument("--type", required=True, help="A / B / C")
    for k in INT_FIELDS:
        pa.add_argument(f"--{k}", type=int, default=0)
    pa.add_argument("--date", help="发布日期 YYYY-MM-DD，默认今天")
    pa.add_argument("--score", type=int, help="选题初评总分 (0-10)")
    pa.add_argument("--hook", help="标题钩子类型（反常识/场景反差/利益反差）")
    pa.add_argument("--url", help="一手来源或作品链接")
    pa.add_argument("--force", action="store_true", help="允许同日同标题强制新增")
    pa.add_argument("--log", default=DEFAULT_LOG)
    pa.set_defaults(fn=cmd_add)

    pu = sub.add_parser("update", help="覆盖更新已有作品的互动数据")
    pu.add_argument("--id", help="作品记录 ID")
    pu.add_argument("--title", help="作品标题（精确匹配）")
    pu.add_argument("--type", help="修正类型 A / B / C")
    for k in INT_FIELDS:
        pu.add_argument(f"--{k}", type=int, default=None)
    pu.add_argument("--score", type=int, default=None)
    pu.add_argument("--hook", default=None)
    pu.add_argument("--url", default=None)
    pu.add_argument("--log", default=DEFAULT_LOG)
    pu.set_defaults(fn=cmd_update)

    pr = sub.add_parser("report", help="按类型输出复盘中位数与配比趋势")
    pr.add_argument("--last", type=int, default=None, help="仅统计最近 N 条（如 --last 14）")
    pr.add_argument("--days", type=int, default=None, help="仅统计最近 D 天")
    pr.add_argument("--log", default=DEFAULT_LOG)
    pr.set_defaults(fn=cmd_report)

    ps = sub.add_parser("status", help="输出当前欠配类别与去重列表（供 Feed 巡航前使用）")
    ps.add_argument("--limit", type=int, default=20, help="展示最近条数上限")
    ps.add_argument("--log", default=DEFAULT_LOG)
    ps.add_argument("--seen", default=None, help="自定义去重台账路径")
    ps.set_defaults(fn=cmd_status)

    psa = sub.add_parser("seen-add", help="登记已推送的 Feed 选题，避免重复推")
    psa.add_argument("--type", required=True, help="A / B / C")
    psa.add_argument("--topic", required=True, help="简短主题/项目名")
    psa.add_argument("--url", default="", help="一手来源 URL")
    psa.add_argument("--note", default="", help="可选备注")
    psa.add_argument("--date", help="推送日期 YYYY-MM-DD，默认今天")
    psa.add_argument("--log", default=DEFAULT_LOG)
    psa.add_argument("--seen", default=None)
    psa.set_defaults(fn=cmd_seen_add)

    psc = sub.add_parser("seen-check", help="检查某关键词或 URL 是否已推送或已发布")
    psc.add_argument("--query", required=True)
    psc.add_argument("--log", default=DEFAULT_LOG)
    psc.add_argument("--seen", default=None)
    psc.set_defaults(fn=cmd_seen_check)

    return p


def main():
    parser = build_parser()
    args = parser.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
