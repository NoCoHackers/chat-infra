import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import guppi


class GuppiTests(unittest.TestCase):
    def test_live_shape(self):
        raw = b'BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nUID:one\r\nDTSTART:20990101T180000Z\r\nSUMMARY:Meetup\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n'
        self.assertEqual(guppi.events(raw)['one/']['title'], 'Meetup')

    def test_baseline_changes_and_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'token').write_text('test-only')
            env = {'GUPPI_HOMESERVER': 'https://matrix.example',
                   'GUPPI_ROOM_ID': '!room', 'GUPPI_FEED_URL': 'https://feed.example',
                   'GUPPI_TOKEN_FILE': str(root / 'token'),
                   'GUPPI_STATE_FILE': str(root / 'state')}
            sent = []

            def fetch(url, **kwargs):
                if '/send/' in url:
                    sent.append((url, kwargs['payload']))
                    return b'{"event_id":"$event"}'
                return b'[]'

            event = {'title': 'Meetup', 'start': '2099-01-01', 'location': '',
                     'url': '', 'description': '', 'status': 'CONFIRMED'}
            with patch.dict(os.environ, env), patch.object(guppi, 'fetch', fetch), \
                    patch.object(guppi, 'events', return_value={'one': event}):
                guppi.main()
                self.assertEqual(sent, [])
                guppi.main()
                self.assertEqual(sent, [])
                baseline = (root / 'state').read_text()
                event['title'] = 'Updated meetup'
                guppi.main()
                self.assertEqual(len(sent), 1)
                self.assertIn('Event updated', sent[0][1]['body'])
                (root / 'state').write_text(baseline)
                guppi.main()
                self.assertEqual(sent[0][0], sent[1][0])
                guppi.main()
                self.assertEqual(len(sent), 2)
                with patch.object(guppi, 'fetch', return_value=json.dumps([
                        {'type': 'm.room.encryption'}]).encode()):
                    with self.assertRaisesRegex(ValueError, 'unencrypted'):
                        guppi.main()


if __name__ == '__main__':
    unittest.main()
