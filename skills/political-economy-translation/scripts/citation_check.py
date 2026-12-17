#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""交付前的引文门禁：括号里不许只剩年份（或“同上”）。

两种常见漏法：

1. 原文是叙述式引用，如 `Burns remarks that ... (2021, 261)`；中文把人名
   译成“伯恩斯说……”后仍照抄 `（2021, 261）`。按规则 4“句中留中文，括号
   附原名”，这里必须写成 `（Burns 2021, 261）`。
2. `（同上）` / `（ibid.）` 没展开，读者不知道“同上”是谁的上文。

脚本扫原文非书目部分与译文（不含参考文献条目），发现后返回 1。没有
`_marx_ref` 时也能跑，不依赖外部语料。

用法::

    python scripts/citation_check.py <原文.md> <译文.md>
    python scripts/citation_check.py <原文.md> <译文.md> --skip-marx
"""
import argparse
import csv
import pathlib
import re
import sys

FRONT = re.compile(r"\A---[ \t]*\r?\n.*?\r?\n---[ \t]*\r?\n", re.S)
REFS_HEAD = re.compile(r"^#{1,6}\s*(?:参考文献|references?|bibliography)\s*$", re.I | re.M)
NOTE_DEF = re.compile(r"^\[\^[^\]]+\]:", re.M)
# 括号里以年份或“同上/ibid.”开头、后面只有页码/定位符的括注
BARE = re.compile(
    r"[（(]\s*((?:19|20)\d{2}[a-z]?(?:\s*[,，:：;；]\s*[^（）()\n]{1,60})?"
    r"|同上|ibid\.?|op\.\s*cit\.?|idem)\s*[）)]")
MARX_CITE = re.compile(r"\((?:Marx|Engels|Marx and Engels|Engels and Marx)\b[^)]*?(?:19|20)\d{2}")


def body_without_refs(text: str) -> str:
    """去掉 front matter 与参考文献条目，保留书目之后的脚注定义。"""
    m = FRONT.match(text)
    if m:
        text = text[m.end():]
    h = REFS_HEAD.search(text)
    if not h:
        return text
    after = text[h.end():]
    note = NOTE_DEF.search(after)
    if note:
        return text[:h.start()] + "\n" + after[note.start():]
    return text[:h.start()]


def scan_bare(text: str):
    findings = []
    for i, line in enumerate(text.splitlines(), 1):
        for m in BARE.finditer(line):
            findings.append((i, m.group(0), line.strip()))
    return findings


def find_marx_csvs(target: pathlib.Path, stem: str):
    """可能的马恩引文产物位置（工作目录在最终稿同级的 _work/<stem>/）。"""
    base = target.parent
    cands = [
        base / f"{stem}_马恩引文.csv",
        base / "_work" / f"{stem}_马恩引文.csv",
        base / "_work" / stem / f"{stem}_马恩引文.csv",
    ]
    return cands


def main(argv=None):
    ap = argparse.ArgumentParser(description="检查译文引文是否缺英文作者姓，并核对马恩引文证据")
    ap.add_argument("source", help="英文原文 Markdown")
    ap.add_argument("target", help="中文译文 Markdown")
    ap.add_argument("--skip-marx", action="store_true",
                    help="明确跳过马恩引文流程检查（没有 _marx_ref 时用；不要默认开）")
    args = ap.parse_args(argv)

    src = body_without_refs(pathlib.Path(args.source).read_text(encoding="utf-8"))
    tgt = body_without_refs(pathlib.Path(args.target).read_text(encoding="utf-8"))
    findings = scan_bare(tgt)
    errors = []

    if findings:
        errors.append(f"发现 {len(findings)} 处缺作者的括号引用（年份/同上）：")
        for line, tok, ctx in findings[:30]:
            hint = "补上句中被译作中文的学者英文姓，如（Burns 2021, 261）" if not tok.startswith(("同上", "ibid", "op.", "idem")) else "展开为“作者 年份, 页码”"
            errors.append(f"  L{line}: {tok}  ← {hint}")
            errors.append(f"        {ctx[:100]}")

    # 原文有马恩署名引用时，要求已经跑过 marx_quotes，并留下采用/备注之一。
    tpath = pathlib.Path(args.target)
    stem = re.sub(r"_zh$", "", tpath.stem)
    if not args.skip_marx and MARX_CITE.search(src):
        found = [p for p in find_marx_csvs(tpath, stem) if p.is_file()]
        if not found:
            errors.append(
                "原文含马恩署名引用，但未找到 "
                f"{stem}_马恩引文.csv（先跑 scripts/marx_quotes.py；"
                "没有 _marx_ref 时显式加 --skip-marx）")
        else:
            try:
                rows = list(csv.DictReader(open(found[0], encoding="utf-8-sig")))
            except Exception as exc:  # noqa: BLE001
                rows = []
                errors.append(f"{found[0].name} 读不出来：{exc}")
            if rows:
                wd = found[0].parent
                notes = wd / f"{stem}_引文采用.csv"
                remarks = wd / f"{stem}_引文备注.csv"
                if not notes.is_file() and not remarks.is_file():
                    errors.append(
                        "马恩引文已匹配，但缺引文采用表或引文备注表；"
                        "逐条裁定后写 引文采用.csv / 引文备注.csv")
                else:
                    print(f"✓ 马恩引文流程：{found[0].name}（{len(rows)} 条），已留采用/备注表")
            else:
                errors.append(f"{found[0].name} 是空的，马恩引文匹配未生效")
    elif args.skip_marx and MARX_CITE.search(src):
        print("! 已按 --skip-marx 跳过马恩引文流程检查")

    if errors:
        print("✗ 引文门禁未通过：")
        print("\n".join(errors))
        return 1
    print(f"✓ 引文门禁：无裸年份或“同上”括注（译文 {len(tgt)} 字）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
