import io
import json
import tempfile
import unittest
from unittest import mock

from resell import rpc


class SignatureListTests(unittest.TestCase):
    def client(self, fast, full):
        client = rpc.Client(tempfile.mkdtemp())
        asked = []

        def call(method, params, cached=False, empty_ok=True, only=None):
            asked.append(only)
            if only == rpc.FAST_LISTS and fast is None:
                raise rpc.RpcError("before signature not found")
            return {rpc.FAST_LISTS: fast, rpc.FULL_LISTS: full}[only]

        client.call = call
        return client, asked

    def test_a_short_list_is_checked_and_the_longer_answer_wins(self):
        client, asked = self.client(["a"], ["a", "b", "c"])
        self.assertEqual(client.signatures("pool", limit=5), ["a", "b", "c"])
        self.assertEqual(asked, [rpc.FAST_LISTS, rpc.FULL_LISTS])

    def test_the_reference_answers_when_the_fast_endpoint_refuses(self):
        client, _ = self.client(None, ["b", "c"])
        self.assertEqual(client.signatures("pool", before="a", limit=2), ["b", "c"])

    def test_a_full_page_is_not_asked_for_twice(self):
        client, asked = self.client(["a", "b"], [])
        self.assertEqual(client.signatures("pool", limit=2), ["a", "b"])
        self.assertEqual(asked, [rpc.FAST_LISTS])

    def test_only_keeps_a_call_on_one_endpoint(self):
        client = rpc.Client(tempfile.mkdtemp())
        self.assertEqual(client.pick("getSignaturesForAddress", {rpc.FULL_LISTS}, rpc.FULL_LISTS).name, rpc.FULL_LISTS)


class IncompleteTransactionTests(unittest.TestCase):
    def test_a_transaction_without_inner_instructions_is_asked_for_elsewhere(self):
        answers = {"http://a": {"meta": {"innerInstructions": None, "logMessages": None}},
                   "http://b": {"meta": {"innerInstructions": [], "logMessages": []}}}
        client = rpc.Client(tempfile.mkdtemp(), [("a", "http://a", 0, 0, ()), ("b", "http://b", 0.01, 0, ())])
        with mock.patch.object(rpc, "urlopen", lambda request, timeout: io.BytesIO(json.dumps({"result": answers[request.full_url]}).encode())):
            self.assertEqual(client.transaction("s"), answers["http://b"])
        self.assertEqual(client.stats["a|getTransaction|incomplete"], 1)


if __name__ == "__main__":
    unittest.main()
