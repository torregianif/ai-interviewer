import json
import os
from io import BytesIO
from unittest import TestCase
from unittest.mock import patch

from local_llm.service import LocalLLMProviderError, request_structured_output


@patch.dict(os.environ, {}, clear=True)
class KeepAliveTests(TestCase):
    def request_body(self):
        response = BytesIO(b'{"model":"test","message":{"content":"{}"}}')
        with patch("local_llm.service.urlopen", return_value=response) as send:
            request_structured_output([], {"type": "object"})
        return json.loads(send.call_args.args[0].data)

    def test_default_keeps_server_policy(self):
        body = self.request_body()
        self.assertNotIn("keep_alive", body)
        self.assertNotIn("keep_alive", body["options"])

    def test_only_top_level_keep_alive_changes(self):
        baseline = self.request_body()
        os.environ["EVALUATION_KEEP_ALIVE_MINUTES"] = "20"
        for _ in range(2):
            self.assertEqual(self.request_body(), {**baseline, "keep_alive": "20m"})

    def test_invalid_minutes_fail_before_sending(self):
        with patch("local_llm.service.urlopen") as send:
            for value in ("", "0", "-1", "1.5", "60m"):
                with self.subTest(value=value):
                    os.environ["EVALUATION_KEEP_ALIVE_MINUTES"] = value
                    with self.assertRaisesRegex(LocalLLMProviderError, "KEEP_ALIVE"):
                        request_structured_output([], {"type": "object"})
            send.assert_not_called()
