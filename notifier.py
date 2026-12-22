"""CHZZK public lounge new-post notifier. Python 3.10+, standard library only."""
import argparse
import html
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

BOARDS = {
    '17': ('📺 같이보기 안내', 0x00FFA3),
    '3': ('🎁 이벤트', 0xF4B942),
    '2': ('🛠️ 업데이트', 0x5865F2),
    '1': ('📢 공지사항', 0xED4245),
    '19': ('🎵 Muzzk', 0xEB65B3),
}
API = 'https://comm-api.game.naver.com/nng_main/v1/community/lounge/chzzk/feed'
BASE = 'https://game.naver.com/lounge/chzzk/board/'
KST = timezone(timedelta(hours=9))
STATE = Path(__file__).with_name('state.json')


def request_json(url, payload=None):
    headers = {'Accept': 'application/json', 'User-Agent': 'CHZZK-Lounge-Notifier/1.1'}
    if payload is None:
        headers['Referer'] = 'https://game.naver.com/'
    else:
        headers['Content-Type'] = 'application/json'
    req = Request(url, data=None if payload is None else json.dumps(payload, ensure_ascii=False).encode('utf-8'), headers=headers)
    try:
        with urlopen(req, timeout=20) as r:
            raw = r.read()
            return json.loads(raw) if raw else None
    except HTTPError as e:
        # Never print webhook URL or response body (secret).
        raise RuntimeError(f'HTTP {e.code}') from None
    except (URLError, TimeoutError, OSError, ValueError) as e:
        raise RuntimeError(f'연결/응답 오류: {type(e).__name__}') from None


def date_kst(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if value > 10**12:
            value /= 1000
        return datetime.fromtimestamp(value, KST)
    if isinstance(value, str):
        if re.fullmatch(r'\d{14}', value):
            return datetime.strptime(value, '%Y%m%d%H%M%S').replace(tzinfo=KST)
        d = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return d.replace(tzinfo=KST) if d.tzinfo is None else d.astimezone(KST)
    raise ValueError('unknown date')


def parse_page(data, board_id):
    if not isinstance(data, dict) or data.get('code', 200) not in (0, 200, '0', '200'):
        raise RuntimeError('라운지 API 응답 코드/형식 변경')
    # The known API has nested feed objects. Locate actual lists of feed records,
    # not arbitrary IDs in comments, metadata, or article bodies.
    lists = []
    empty = False
    def walk(node):
        nonlocal empty
        if isinstance(node, dict):
            for k, v in node.items():
                if k in ('feeds', 'feedList', 'list', 'items', 'content', 'data', 'result') and v == []:
                    empty = True
                if k not in ('contents', 'comments', 'user', 'buff'):
                    walk(v)
        elif isinstance(node, list):
            if any(isinstance(x, dict) and ('feedId' in x or isinstance(x.get('feed'), dict) and 'feedId' in x['feed']) for x in node):
                lists.append(node)
            else:
                for x in node:
                    walk(x)
    walk(data)
    if not lists:
        if empty:
            return []
        raise RuntimeError('게시글 목록을 찾지 못함: API 형식 확인 필요')
    out = {}
    for records in lists:
        for item in records:
            if not isinstance(item, dict):
                raise RuntimeError('게시글 레코드 형식 변경')
            feed = item.get('feed', item)
            if not isinstance(feed, dict):
                raise RuntimeError('feed 형식 변경')
            board = item.get('board') or feed.get('board') or {}
            actual_board = board.get('boardId') if isinstance(board, dict) else None
            actual_board = actual_board or feed.get('boardId') or item.get('boardId')
            if actual_board is not None and str(actual_board) != board_id:
                continue
            fid = str(feed.get('feedId', ''))
            title = feed.get('title')
            if not fid.isdigit() or not isinstance(title, str) or not title.strip():
                raise RuntimeError('게시글 ID/제목 형식 변경')
            try:
                created = date_kst(feed.get('createdDate') or feed.get('createdAt'))
            except (ValueError, TypeError, OverflowError, OSError):
                raise RuntimeError('게시글 작성일 형식 변경') from None
            out[fid] = {'id': fid, 'title': ' '.join(html.unescape(title).split()), 'created': created.isoformat()}
    return sorted(out.values(), key=lambda p: (p['created'], int(p['id'])))


def fetch(board_id, page=0):
    query = urlencode({'offset': page, 'limit': 30, 'order': 'NEW', 'boardId': board_id, 'buffFilteringYN': 'N'})
    return parse_page(request_json(API + '?' + query), board_id)


def read_state():
    if not STATE.exists():
        return {}
    state = json.loads(STATE.read_text(encoding='utf-8'))
    if not isinstance(state, dict):
        raise RuntimeError('state.json 손상')
    for entry in state.values():
        if not isinstance(entry, dict) or not isinstance(entry.get('seen'), list) or not isinstance(entry.get('cutoff'), str):
            raise RuntimeError('state.json 손상')
        date_kst(entry['cutoff'])
    return state


def save_state(state):
    temp = STATE.with_suffix('.tmp')
    temp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temp.replace(STATE)


def webhook_url():
    url = os.environ.get('DISCORD_WEBHOOK_URL', '').strip()
    parsed = urlsplit(url)
    if parsed.scheme != 'https' or parsed.netloc != 'discord.com' or not re.fullmatch(r'/api(?:/v\d+)?/webhooks/\d+/[\w-]+', parsed.path) or parsed.query or parsed.fragment:
        raise RuntimeError('DISCORD_WEBHOOK_URL 시크릿을 확인하세요')
    return url + '?wait=true'


def send(url, embed):
    request_json(url, {'username': '치지직 공식 소식', 'allowed_mentions': {'parse': []}, 'embeds': [embed]})


def embed_for(board_id, post):
    label, color = BOARDS[board_id]
    return {'author': {'name': label}, 'title': post['title'][:256], 'url': BASE + 'detail/' + post['id'], 'color': color, 'timestamp': post['created'], 'footer': {'text': '치지직 공식 라운지'}}


def collect_new(board_id, entry, first):
    seen = set(entry['seen'])
    cutoff = entry['cutoff']
    posts = {p['id']: p for p in first}
    # Page further only if the first page is full of new records; official boards
    # are low-volume. At most five pages per board to limit requests.
    page = first
    for n in range(1, 5):
        if len(page) < 30 or any(p['id'] in seen or p['created'] < cutoff for p in page):
            break
        time.sleep(1)
        page = fetch(board_id, n)
        if page and all(p['id'] in posts for p in page):
            raise RuntimeError('페이지 반복: API 확인 필요')
        posts.update((p['id'], p) for p in page)
    else:
        if len(page) == 30 and not any(p['id'] in seen or p['created'] < cutoff for p in page):
            raise RuntimeError('5페이지 이상 신규 글: 수동 확인 필요')
    return sorted((p for p in posts.values() if p['id'] not in seen and p['created'] >= cutoff), key=lambda p: (p['created'], int(p['id'])))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=['run', 'test', 'check'], default='run')
    mode = parser.parse_args().mode
    url = webhook_url() if mode != 'check' else None
    state = read_state() if mode == 'run' else {}
    errors = []
    for board_id, (label, _) in BOARDS.items():
        try:
            scan_started = datetime.now(KST).replace(microsecond=0).isoformat()
            first = fetch(board_id)
            print(f'{label}: {len(first)}개 조회', flush=True)
            if not first and board_id not in state:
                raise RuntimeError('초기 게시글 목록이 비어 있음: 확인 필요')
            if mode == 'check':
                for p in reversed(first[:]):
                    print(p['id'], p['created'], p['title'])
            elif mode == 'test':
                example = embed_for(board_id, first[-1])
                example['description'] = '연결 테스트입니다. 새 글 알림이 아닙니다.'
                send(url, example)
            elif board_id not in state:
                # Record current articles silently; future new posts only.
                state[board_id] = {'seen': [p['id'] for p in first], 'cutoff': scan_started}
                save_state(state)
                print(f'{label}: 초기화 완료 (기존 글 전송 안 함)')
            else:
                for post in collect_new(board_id, state[board_id], first):
                    send(url, embed_for(board_id, post))
                    state[board_id]['seen'].append(post['id'])
                    save_state(state)
                    print(f'{label}: {post["id"]} 전송 완료')
                    time.sleep(1)
        except (RuntimeError, ValueError, OSError) as e:
            print(f'{label}: {e}', file=sys.stderr, flush=True)
            errors.append(board_id)
            if str(e) in ('HTTP 403', 'HTTP 429'):
                print('접근 제한: 이번 회차 중단. 반복 시 워크플로 비활성화 후 확인.', file=sys.stderr)
                break
        time.sleep(1)
    return 1 if errors else 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (RuntimeError, ValueError, OSError) as e:
        print(f'실행 실패: {e}', file=sys.stderr)
        sys.exit(1)
