"""异步日志机制的单元测试（不依赖外部服务）。"""

import logging
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import logging_config


class TestAsyncLogging(unittest.TestCase):
    def tearDown(self):
        logging_config.shutdown_logging()

    def test_setup_is_idempotent(self):
        logging_config.setup_logging(level=logging.INFO)
        logging_config.setup_logging(level=logging.INFO)
        self.assertTrue(logging_config._listeners)

    def test_logs_reach_file_handler(self):
        with tempfile.TemporaryDirectory() as tmp:
            log_path = os.path.join(tmp, "sub", "stocks.log")
            logging_config.setup_logging(level=logging.INFO, log_file=log_path)
            logging_config.get_logger("test.async").info("async-log-marker")
            logging_config.shutdown_logging()
            with open(log_path, encoding="utf-8") as f:
                self.assertIn("async-log-marker", f.read())

    def test_shutdown_is_safe_when_not_configured(self):
        logging_config.shutdown_logging()


if __name__ == "__main__":
    unittest.main()
