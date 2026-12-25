"""Run: python3 -m unittest discover -s scripts"""
import contextlib, io, json, os, tempfile, unittest

import stats

T = "2026-03-0{}T12:00:00Z"
M = 1_000_000


class StatsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        reply = {"type": "assistant", "uuid": "r1", "timestamp": T.format(1), "message": {
            "id": "m1", "model": "claude-opus-5-6",
            "usage": {"input_tokens": M, "output_tokens": M, "cache_read_input_tokens": M,
                      "cache_creation_input_tokens": M, "cache_creation": {"ephemeral_1h_input_tokens": M}},
            "content": [{"type": "text", "text": "You're absolutely right, SECRET"},
                        {"type": "tool_use", "name": "mcp__SECRETSERVER__go"}]}}
        rows = [
            {"type": "user", "uuid": "u1", "timestamp": T.format(1), "sessionId": "s",
             "message": {"content": "please SECRET"}},
            {"type": "user", "timestamp": T.format(1), "message": {"content": [{"type": "tool_result"}]}},
            {"type": "user", "timestamp": T.format(2), "message": {"content": "[Request interrupted by user]"}},
            {"type": "system", "subtype": "compact_boundary", "timestamp": T.format(2)},
            reply, reply]
        self.write("logs/SECRETPROJECT/a.jsonl", "\n".join(map(json.dumps, rows)))

    def write(self, name, content):
        path = os.path.join(self.tmp.name, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return path

    def run_main(self, *args):
        out = os.path.join(self.tmp.name, "out")
        with contextlib.redirect_stdout(io.StringIO()):
            stats.main(["--year", "2026", "--out", out, "--logs", os.path.join(self.tmp.name, "logs"), *args])
        with open(os.path.join(out, "stats.json")) as f, open(os.path.join(out, "card.html")) as c:
            return json.load(f), c.read()

    def test_counts_cost_and_no_leaks(self):
        s, card = self.run_main()
        self.assertEqual(s["tokens"], 4 * M)
        self.assertEqual(s["cost_usd"], 32)  # 4 in + 20 out + 0.2 read + 8 one-hour write
        self.assertEqual((s["esc"], s["youre_right"], s["memory_wipes"], s["please"]), (1, 1, 1, 1))
        self.assertEqual(s["tools"], {"MCP tools": 1})
        self.assertNotIn("SECRET", json.dumps(s) + card)

    def test_hide_and_untrusted_friend_file(self):
        friend = self.write("f.json", json.dumps({"tokens": "</script><b>", "esc": 3}))
        s, card = self.run_main("--hide", "cost_usd", "--versus", friend)
        self.assertNotIn("cost_usd", s)
        self.assertNotIn("</script><b>", card)
        self.assertIn('"esc": 3', card)


if __name__ == "__main__":
    unittest.main()
