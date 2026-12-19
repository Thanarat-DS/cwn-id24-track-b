import json
import unittest
from types import SimpleNamespace

from aiohttp import web
from aiohttp.test_utils import TestServer

from ai.eval.stream_client import stream_chat
from ai.common.triage import build_answer
from ai.eval.run_eval import evaluate


class StreamClientTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        async def completion(request):
            body = await request.json()
            self.assertEqual(body["model"], "trained")
            self.assertTrue(body["stream"])
            self.assertEqual(body["stream_options"], {"include_usage": True})
            self.assertTrue(body["logprobs"])
            self.assertEqual(body["top_logprobs"], 1)
            response = web.StreamResponse(status=200, headers={
                "Content-Type": "text/event-stream", "X-Request-Id": "abc123",
                "X-Upstream": "127.0.0.1:8201"})
            await response.prepare(request)
            events = [
                {"choices": [{"delta": {"content": "{\"category\":"}, "logprobs": {"content": [{"token": "{\"category\":", "logprob": -0.01}]}}]},
                {"choices": [{"delta": {"content": "\"BILLING\",\"intent\":\"check_status\",\"reply\":\"We can help with that.\"}"},
                             "logprobs": {"content": [{"token": "\"BILLING\"", "logprob": -0.1}, {"token": ",\"intent\":\"check_status\",\"reply\":\"We can help with that.\"}", "logprob": -0.01}]}}]},
                {"choices": [], "usage": {"completion_tokens": 14}},
            ]
            for event in events:
                await response.write(f"data: {json.dumps(event)}\n\n".encode())
            await response.write(b"data: [DONE]\n\n")
            return response
        app = web.Application()
        app.router.add_post("/v1/chat/completions", completion)
        self.server = TestServer(app)
        await self.server.start_server()

    async def asyncTearDown(self):
        await self.server.close()

    async def test_stream_contract_and_answer_schema(self):
        result = await stream_chat([{"role": "user", "content": "hello"}], "trained",
                                  url=str(self.server.make_url("/v1/chat/completions")), timeout=2)
        self.assertEqual(result["status"], 200)
        self.assertEqual(result["request_id"], "abc123")
        self.assertEqual(result["x_upstream"], "127.0.0.1:8201")
        self.assertFalse(result["stream_broken"])
        self.assertIsNotNone(result["t_first"])
        self.assertEqual(result["completion_tokens"], 14)
        answer, raw = build_answer(result["text"], result["logprobs"])
        self.assertEqual(answer["category"], "BILLING")
        self.assertEqual(answer["intent"], "check_status")
        self.assertEqual(raw["logprobs"], [{"token": "\"BILLING\"", "logprob": -0.1}])

    async def test_evaluator_record_schema(self):
        args = SimpleNamespace(model="trained", url=str(self.server.make_url("/v1/chat/completions")),
                               api_key="fake-key", concurrency=4, tag="hw-24b-hjtve1")
        rows = [{"id": "123", "messages": [{"role": "user", "content": "hello"}],
                 "truth": {"category": "BILLING", "intent": "check_status"}}]
        records = await evaluate(rows, args)
        self.assertEqual(len(records), 1)
        record = records[0]
        self.assertEqual(record["id"], "123")
        self.assertEqual(record["answer"]["category"], "BILLING")
        self.assertEqual(record["truth"], rows[0]["truth"])
        self.assertEqual(record["raw"]["completion_tokens"], 14)
        self.assertEqual(record["request_id"], "abc123")
        self.assertEqual(record["status"], 200)
        self.assertIsNone(record["error"])


if __name__ == "__main__":
    unittest.main()
