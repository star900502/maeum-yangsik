"""벨과사전 웹툰DB 엑셀 → 마음의 양식 자동완성 목록(catalog.json)

사용법 (마음의양식 폴더에서):
    python tools/build_catalog.py
    python tools/build_catalog.py --xlsx ../벨과사전_웹툰DB.xlsx --out catalog.json

- 엑셀은 읽기만 해요.
- 작품×플랫폼마다 한 항목: {title, platform, author, url, days, tags}
- 기존 catalog.json에 있던 항목 중 엑셀에 없는 것(예: '일간 알바')은 그대로 남겨요.
- 결말(스포) 열은 넣지 않아요.
"""
import argparse
import json
import sys
from pathlib import Path

import openpyxl

HERE = Path(__file__).resolve().parent.parent  # 마음의양식 폴더

# 엑셀 플랫폼 이름 → 앱의 PLATFORMS 이름
PLATFORM_MAP = {
    '리디': '리디', '리디북스': '리디',
    '봄툰': '봄툰',
    '레진코믹스': '레진', '레진': '레진',
    '미스터블루': '미스터블루',
}

# 작품DB 열 (0부터): A 작품ID, B 제목, C 글 작가, D 그림 작가, F 수위, H 연재상태, K~O 통합태그
COL_ID, COL_TITLE, COL_WRITER, COL_ARTIST = 0, 1, 2, 3
TAG_COLS = range(10, 15)  # K, L, M, N, O
# 작품_플랫폼 열: A 작품ID, C 플랫폼, D 작품 링크
P_ID, P_PLAT, P_URL = 0, 2, 3


def cell(v):
    return str(v).strip() if v is not None else ''


def split_tags(v):
    return [t.strip() for t in cell(v).replace('，', ',').split(',') if t.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--xlsx', default=str(HERE.parent / '벨과사전_웹툰DB.xlsx'))
    ap.add_argument('--out', default=str(HERE / 'catalog.json'))
    args = ap.parse_args()

    wb = openpyxl.load_workbook(args.xlsx, read_only=True, data_only=True)

    works = {}
    for r in list(wb['작품DB'].iter_rows(values_only=True))[1:]:
        if not r or not cell(r[COL_ID]) or not cell(r[COL_TITLE]):
            continue
        writer, artist = cell(r[COL_WRITER]), cell(r[COL_ARTIST])
        if writer and artist and writer != artist:
            author = f'{writer} · {artist}'
        else:
            author = writer or artist
        tags = []
        for c in TAG_COLS:
            for t in split_tags(r[c] if c < len(r) else None):
                if t not in tags:
                    tags.append(t)
        works[cell(r[COL_ID])] = {'title': cell(r[COL_TITLE]), 'author': author, 'tags': tags}

    items, skipped = [], []
    for r in list(wb['작품_플랫폼'].iter_rows(values_only=True))[1:]:
        if not r or not cell(r[P_ID]):
            continue
        w = works.get(cell(r[P_ID]))
        plat = PLATFORM_MAP.get(cell(r[P_PLAT]))
        if not w or not plat:
            skipped.append((cell(r[P_ID]), cell(r[P_PLAT])))
            continue
        url = cell(r[P_URL])
        items.append({
            'title': w['title'],
            'platform': plat,
            'author': w['author'],
            'url': url if url.startswith('http') else '',
            'days': [],
            'tags': w['tags'],
        })

    # 기존 항목 중 엑셀에 없는 것은 유지 (제목+구매처 기준)
    out = Path(args.out)
    key = lambda c: (c.get('title', '').replace(' ', ''), c.get('platform', ''))
    new_keys = {key(c) for c in items}
    new_titles = {c['title'].replace(' ', '') for c in items}
    kept = []
    if out.exists():
        old = json.loads(out.read_text(encoding='utf-8'))
        old = old if isinstance(old, list) else old.get('books', [])
        for c in old:
            if key(c) in new_keys:
                continue
            if not c.get('platform') and c.get('title', '').replace(' ', '') in new_titles:
                continue  # 구매처 없이 넣어둔 같은 제목은 엑셀 항목으로 대체
            kept.append(c)

    result = kept + sorted(items, key=lambda c: (c['title'], c['platform']))
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(f'작품 {len(works)}개, 항목 {len(items)}개 + 기존 유지 {len(kept)}개 → {out.name} ({len(result)}개)')
    if skipped:
        print(f'건너뜀 {len(skipped)}줄 (작품ID 없음/모르는 플랫폼): {skipped[:5]}', file=sys.stderr)


if __name__ == '__main__':
    main()
