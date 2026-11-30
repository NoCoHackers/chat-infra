import unittest
from datetime import datetime, timedelta, timezone

import guppi


class ReminderTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2030, 1, 1, tzinfo=timezone.utc)
        self.event = dict(title='Meetup', start=(self.now + timedelta(hours=24)).isoformat(),
                          location='Library', status='CONFIRMED', description='Hello', url='')

    def pending(self, event, announced=None):
        return guppi.plan({'one': event}, {'version': 2, 'announced': announced or {}},
                          self.now)[1]

    def test_window(self):
        for hours, expected in [(-1, 0), (0, 1), (48, 1), (49, 0)]:
            event = dict(self.event, start=(self.now + timedelta(hours=hours)).isoformat())
            self.assertEqual(len(self.pending(event)), expected)

    def test_only_material_followups(self):
        old = {'one': self.event}
        for key, value, count in [('title', 'New title', 0), ('description', 'Edited', 0),
                                  ('url', 'https://example.org', 0), ('location', 'Cafe', 1),
                                  ('status', 'CANCELLED', 1),
                                  ('start', (self.now + timedelta(days=10)).isoformat(), 1)]:
            self.assertEqual(len(self.pending(dict(self.event, **{key: value}), old)), count)
        self.assertEqual(self.pending(self.event, old), [])

    def test_rescheduled_event_waits_for_new_window(self):
        far = dict(self.event, start=(self.now + timedelta(days=7)).isoformat())
        waiting = dict(far, _waiting_for_reminder=True)
        saved = {'version': 2, 'announced': {'one': waiting}}
        for event in (far, dict(far, location='Another venue'),
                      dict(far, status='CANCELLED')):
            self.assertEqual(guppi.plan({'one': event}, saved, self.now)[1], [])
        later = self.now + timedelta(days=5)
        pending = guppi.plan({'one': far}, saved, later)[1]
        self.assertEqual(pending, [('one', far, False)])
        self.assertEqual(guppi.plan({'one': dict(far, status='CANCELLED')},
                                    saved, later)[1], [])

    def test_cancelled_unannounced_is_quiet(self):
        self.assertEqual(self.pending(dict(self.event, status='CANCELLED')), [])

    def test_legacy_migration(self):
        announced, pending = guppi.plan({'one': self.event}, {'one': self.event}, self.now)
        self.assertEqual(pending, [])
        self.assertIn('one', announced)
        far = dict(self.event, start=(self.now + timedelta(days=10)).isoformat())
        announced, pending = guppi.plan({'one': far}, {'one': far}, self.now)
        self.assertEqual(announced, {})
        self.assertEqual(pending, [])

    def test_fresh_install_reminds(self):
        self.assertEqual(len(guppi.plan({'one': self.event}, None, self.now)[1]), 1)

    def test_retained_history_prevents_repost(self):
        announced, _ = guppi.plan({}, {'version': 2, 'announced': {'one': self.event}}, self.now)
        self.assertEqual(self.pending(self.event, announced), [])


if __name__ == '__main__':
    unittest.main()
