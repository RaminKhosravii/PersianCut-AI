import sys
import threading
import time
import unittest

from persiancut.processes import ProcessRunner


class ProcessRunnerTests(unittest.TestCase):
    def test_cancel_interrupts_child_that_is_not_writing_output(self):
        updates = []
        runner = ProcessRunner(updates.append, lambda _line: None, terminate_timeout=1)
        errors = []

        def execute():
            try:
                runner.run(
                    "silent child",
                    [sys.executable, "-c", "import time; time.sleep(30)"],
                )
            except Exception as exc:  # pragma: no cover - failure is asserted below
                errors.append(exc)

        worker = threading.Thread(target=execute)
        worker.start()
        deadline = time.monotonic() + 5
        while runner.proc is None and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertIsNotNone(runner.proc, "child process did not start")

        started = time.monotonic()
        runner.cancel()
        worker.join(timeout=5)

        self.assertFalse(worker.is_alive(), "cancel did not release the run loop")
        self.assertEqual(errors, [])
        self.assertEqual(runner.task.status, "Cancelled")
        self.assertLess(time.monotonic() - started, 5)

    def test_successful_command_reports_completed(self):
        updates = []
        logs = []
        runner = ProcessRunner(updates.append, logs.append)
        code = runner.run(
            "successful child",
            [sys.executable, "-c", "print('hello')"],
        )
        self.assertEqual(code, 0)
        self.assertEqual(runner.task.status, "Completed")
        self.assertIn("hello", logs)

    def test_invalid_empty_command_is_rejected(self):
        runner = ProcessRunner(lambda _task: None, lambda _line: None)
        with self.assertRaises(ValueError):
            runner.run("invalid", [])


if __name__ == "__main__":
    unittest.main()
