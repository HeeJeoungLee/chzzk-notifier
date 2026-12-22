import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import notifier as n


def sample(fid=123, board=17, title='테스트 &amp; 안내', date='20261215102000'):
    return {'feed': {'feedId': fid, 'title': title, 'createdDate': date}, 'board': {'boardId': board}}


class Tests(unittest.TestCase):
    def test_parse(self):
        posts = n.parse_page({'code': 200, 'content': {'feedList': [sample(), sample(124, 3)]}}, '17')
        self.assertEqual(len(posts), 1)
        self.assertEqual(posts[0]['title'], '테스트 & 안내')
        self.assertEqual(posts[0]['created'], '2026-12-15T10:20:00+09:00')
        self.assertTrue(n.embed_for('17', posts[0])['url'].endswith('/123'))

    def test_bad_schema(self):
        with self.assertRaises(RuntimeError):
            n.parse_page({'content': {'unknown': 1}}, '17')
        with self.assertRaises(RuntimeError):
            n.parse_page({'code': 403, 'content': []}, '17')

    def test_dedup_and_cutoff(self):
        posts = n.parse_page({'content': [sample(1), sample(2), sample(3, date='20261214102000')]}, '17')
        self.assertEqual([p['id'] for p in n.collect_new('17', {'seen': ['1'], 'cutoff': '2026-12-15T00:00:00+09:00'}, posts)], ['2'])

    def test_initial_then_new_then_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(n, 'STATE', Path(tmp)/'state.json'), patch.object(n, 'BOARDS', {'17': ('같이보기', 1)}), patch.object(n, 'webhook_url', return_value='mock'), patch.object(n.time, 'sleep'), patch.object(n, 'send') as send, patch('sys.argv', ['notifier.py']):
            future = '20991215102000'
            first = n.parse_page({'content': [sample(1, date=future)]}, '17')
            second = n.parse_page({'content': [sample(1, date=future), sample(2, date=future)]}, '17')
            with patch.object(n, 'fetch', return_value=first):
                self.assertEqual(n.main(), 0)
                send.assert_not_called()
            with patch.object(n, 'fetch', return_value=second):
                self.assertEqual(n.main(), 0)
                self.assertEqual(n.main(), 0)
                send.assert_called_once()
            self.assertEqual(n.read_state()['17']['seen'], ['1', '2'])

    def test_failure_not_marked_seen(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(n, 'STATE', Path(tmp)/'state.json'), patch.object(n, 'BOARDS', {'17': ('같이보기', 1)}), patch.object(n, 'webhook_url', return_value='mock'), patch.object(n.time, 'sleep'), patch('sys.argv', ['notifier.py']):
            n.save_state({'17': {'seen': [], 'cutoff': '2020-01-01T00:00:00+09:00'}})
            posts = n.parse_page({'content': [sample()]}, '17')
            with patch.object(n, 'fetch', return_value=posts), patch.object(n, 'send', side_effect=RuntimeError('HTTP 500')):
                self.assertEqual(n.main(), 1)
            self.assertEqual(n.read_state()['17']['seen'], [])

    def test_five_boards(self):
        self.assertEqual(set(n.BOARDS), {'17', '3', '2', '1', '19'})
        for board in ('1', '19'):
            post = n.parse_page({'content': [sample(board=int(board)), sample(124, 3)]}, board)[0]
            embed = n.embed_for(board, post)
            self.assertEqual(embed['author']['name'], n.BOARDS[board][0])
            self.assertEqual(embed['color'], n.BOARDS[board][1])

    def test_upgrade_preserves_existing_state(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(n, 'STATE', Path(tmp)/'state.json'), patch.object(n, 'webhook_url', return_value='mock'), patch.object(n.time, 'sleep'), patch.object(n, 'send') as send, patch('sys.argv', ['notifier.py']):
            original = {b: {'seen': [str(100+int(b))], 'cutoff': '2020-01-01T00:00:00+09:00'} for b in ('17', '3', '2')}
            n.save_state(original)
            def fetch(board):
                return n.parse_page({'content': [sample(100+int(board), int(board), date='20991215102000')]}, board)
            with patch.object(n, 'fetch', side_effect=fetch):
                self.assertEqual(n.main(), 0)
                send.assert_not_called()
                state = n.read_state()
                for board in original:
                    self.assertEqual(state[board], original[board])
                self.assertEqual(state['1']['seen'], ['101'])
                self.assertEqual(state['19']['seen'], ['119'])
                self.assertEqual(n.main(), 0)
                send.assert_not_called()

if __name__ == '__main__':
    unittest.main()
