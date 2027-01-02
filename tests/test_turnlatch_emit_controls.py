"""Regression test: QUEUE and ALERT emissions must strip non-printable control chars."""
from datetime import datetime, timedelta
import time
import unittest

from turnlatch import Assistant, IST


class TurnLatchEmitControlsTest(unittest.TestCase):
    def test_control_chars_stripped_from_queue_and_alert(self) -> None:
        log = []
        bot = Assistant(":memory:", log.append, delay=0.02)
        self.addCleanup(bot.db.close)

        bot.submit("Remind me to \x1b[31mcall\x07\x08\x7f\x9bSam at 6 PM")
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            with bot.lock:
                if not bot.busy:
                    break
            time.sleep(0.002)
        bot.tick(datetime.now(IST) + timedelta(days=2))

        queue_lines = [line for line in log if line.startswith("QUEUE   ")]
        alert_lines = [line for line in log if line.startswith("ALERT   ")]
        self.assertEqual(len(queue_lines), 1)
        self.assertEqual(len(alert_lines), 1)
        for line in queue_lines + alert_lines:
            self.assertTrue(all(ch.isprintable() for ch in line), f"control char leaked: {line!r}")


if __name__ == "__main__":
    unittest.main()
