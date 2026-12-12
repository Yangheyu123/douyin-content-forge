#!/usr/bin/env python3
"""抖音多图作品数据日志：记录发布数据，按类型复盘中位数。

用法:
  post_log.py add --title 标题 --type A --plays 400 --likes 30 --collects 12 \
      --comments 3 --shares 2 --followers 2 [--date 2026-12-12] [--log 路径]
  post_log.py report [--log 路径]

类型: A=工具/开源(收藏引擎) B=概念思辨(点赞评论引擎) C=议题时代(破圈)
默认日志: ~/workspace/douyin-content/post-log.csv
"""
import argparse, csv, os, statistics as st, sys
from collections import defaultdict
from datetime import date

FIELDS = ["date", "title", "type", "plays", "likes", "collects",
          "comments", "shares", "followers"]
DEFAULT_LOG = os.path.expanduser("~/workspace/douyin-content/post-log.csv")


def load(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def cmd_add(a):
    if a.type not in "ABC" or len(a.type) != 1:
        sys.exit("type 必须是 A、B 或 C")
    os.makedirs(os.path.dirname(a.log), exist_ok=True)
    new = not os.path.exists(a.log)
    with open(a.log, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow({"date": a.date or date.today().isoformat(), "title": a.title,
                    "type": a.type, "plays": a.plays, "likes": a.likes,
                    "collects": a.collects, "comments": a.comments,
                    "shares": a.shares, "followers": a.followers})
    print(f"已记录: [{a.type}] {a.title} -> {a.log}")


def med(vals):
    return round(st.median(vals), 3) if vals else None


def cmd_report(a):
    rows = load(a.log)
    if not rows:
        sys.exit(f"日志为空或不存在: {a.log}")
    for r in rows:
        for k in FIELDS[3:]:
            r[k] = int(r[k] or 0)
    groups = defaultdict(list)
    for r in rows:
        groups[r["type"]].append(r)
    print(f"共 {len(rows)} 条，按类型中位数（调配比看中位数，不看单条爆款）:")
    for t in "ABC":
        g = groups.get(t, [])
        if not g:
            print(f"  {t} 类: 无数据")
            continue
        print(f"  {t} 类 {len(g)} 条 | 播放中位 {med([r['plays'] for r in g])} "
              f"| 藏赞比 {med([r['collects']/r['likes'] for r in g if r['likes']])} "
              f"| 转赞比 {med([r['shares']/r['likes'] for r in g if r['likes']])} "
              f"| 评赞比 {med([r['comments']/r['likes'] for r in g if r['likes']])} "
              f"| 涨粉中位 {med([r['followers'] for r in g])}")
    if len(rows) < 14:
        print(f"提示: 还差 {14 - len(rows)} 条满 14 条，满了再调配比。")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    pa = sub.add_parser("add")
    pa.add_argument("--title", required=True)
    pa.add_argument("--type", required=True)
    for k in FIELDS[3:]:
        pa.add_argument(f"--{k}", type=int, default=0)
    pa.add_argument("--date")
    pa.add_argument("--log", default=DEFAULT_LOG)
    pa.set_defaults(fn=cmd_add)
    pr = sub.add_parser("report")
    pr.add_argument("--log", default=DEFAULT_LOG)
    pr.set_defaults(fn=cmd_report)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
