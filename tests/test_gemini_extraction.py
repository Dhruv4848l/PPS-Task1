import hashlib
import io
import json
import shutil
from pathlib import Path
from unittest.mock import Mock
from urllib.error import HTTPError

import pytest

from call_parser import load_batch, parse_call
from gemini_extraction import (
    EXTRACTION_VERSION,
    MAX_ATTEMPTS,
    MODEL_ID,
    RESPONSE_SCHEMA,
    GeminiClient,
    GeminiFailure,
    MissingGeminiKey,
    extract_calls,
)


BATCH = Path(__file__).resolve().parents[1] / "data" / "batch-afternoon"


@pytest.fixture
def calls():
    batch = load_batch(BATCH)
    return [call for history in batch.calls_by_lead.values() for call in history]


def response_for(call):
    line = call.transcript.splitlines()[0]
    evidence = [{"call_id": call.call_id, "line_number": 1, "line": line}]
    return {
        "call_id": call.call_id,
        "summary": {"text": "Opening line recorded", "evidence": evidence},
        "facts": [{"kind": "quote", "detail": line, "scope": None, "amount_inr": None, "evidence": evidence}],
    }


@pytest.fixture
def mocked_gemini(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "unit-test-value")
    client = Mock(spec=GeminiClient)
    client.generate.side_effect = lambda call: json.dumps(response_for(call))
    return client, Mock(return_value=client)


def test_all_28_calls_cold_then_warm_without_key(calls, mocked_gemini, monkeypatch, tmp_path):
    client, factory = mocked_gemini
    cache, env = tmp_path / "cache", tmp_path / ".env"
    cold = extract_calls(calls, cache, env_file=env, client_factory=factory)
    assert len(cold.facts_by_call) == len(cold.extracted_call_ids) == client.generate.call_count == 28
    assert [item.args[0].call_id for item in client.generate.call_args_list] == [call.call_id for call in calls]
    assert not cold.cached_call_ids and not cold.failures
    entries = [json.loads(path.read_text(encoding="utf-8")) for path in cache.glob("*.json")]
    metadata = {entry["metadata"]["call_id"]: entry["metadata"] for entry in entries}
    assert len(entries) == len(metadata) == 28
    for call in calls:
        assert metadata[call.call_id] == {
            "call_id": call.call_id, "sha256": hashlib.sha256(call.path.read_bytes()).hexdigest(),
            "model_id": MODEL_ID, "extraction_version": EXTRACTION_VERSION,
        }
    monkeypatch.delenv("GEMINI_API_KEY")
    client.reset_mock()
    factory.reset_mock()
    warm = extract_calls(calls, cache, env_file=env, client_factory=factory)
    assert cold.facts_by_call == warm.facts_by_call
    assert len(warm.cached_call_ids) == 28
    assert not warm.extracted_call_ids and not warm.failures
    factory.assert_not_called()
    client.generate.assert_not_called()


def test_edit_to_one_copied_call_invalidates_only_that_entry(mocked_gemini, tmp_path):
    client, factory = mocked_gemini
    copied = shutil.copytree(BATCH, tmp_path / "batch")
    cache = tmp_path / "cache"
    batch = load_batch(copied)
    calls = [call for history in batch.calls_by_lead.values() for call in history]
    extract_calls(calls, cache, client_factory=factory)
    client.reset_mock()
    path = copied / "calls" / "call_6584.txt"
    path.write_bytes(path.read_bytes().replace(b"Hello,", b"Hi,", 1))
    changed = [parse_call(path) if call.path == path else call for call in calls]
    run = extract_calls(changed, cache, client_factory=factory)
    assert run.extracted_call_ids == ("6584",)
    assert len(run.cached_call_ids) == 27
    assert list(run.facts_by_call) == [call.call_id for call in changed]
    assert client.generate.call_count == 1
    assert client.generate.call_args.args[0].call_id == "6584"
    assert len(list(cache.glob("*.json"))) == 29


@pytest.mark.parametrize("bad_case", [
    "invalid-json", "invalid-schema", "fabricated-evidence", "wrong-call", "wrong-line-number",
    "fabricated-quote", "auto-note", "invented-speaker",
])
def test_bad_responses_are_logged_and_never_cached(bad_case, mocked_gemini, tmp_path, caplog):
    client, factory = mocked_gemini
    call = parse_call(BATCH / "calls" / f"call_{'4189' if bad_case == 'auto-note' else '6584'}.txt")
    answer = response_for(call)
    evidence = answer["facts"][0]["evidence"][0]
    if bad_case == "invalid-schema":
        answer["facts"][0]["amount_inr"] = "secret-from-remote-error"
    if bad_case == "fabricated-evidence":
        evidence["line"] = "Fabricated transcript text"
    if bad_case == "wrong-call":
        evidence["call_id"] = "9999"
    if bad_case == "wrong-line-number":
        evidence["line_number"] = 2
    if bad_case == "fabricated-quote":
        answer["facts"][0]["detail"] = "Fabricated quote"
    if bad_case == "auto-note":
        evidence["line"] = "lead_quality: Warm"
    if bad_case == "invented-speaker":
        evidence["line"] = f"Nikhil: {evidence['line']}"
    client.generate.side_effect = None
    client.generate.return_value = "{bad json" if bad_case == "invalid-json" else json.dumps(answer)
    cache = tmp_path / "cache"
    run = extract_calls([call], cache, client_factory=factory)
    assert set(run.failures) == {call.call_id}
    assert not run.facts_by_call and not cache.exists()
    assert client.generate.call_count == 1
    assert f"Call {call.call_id} attempt 1/{MAX_ATTEMPTS}: {run.failures[call.call_id]}" in caplog.text
    assert "secret-from-remote-error" not in caplog.text


def test_unlabelled_6584_evidence_verbatim(mocked_gemini, tmp_path):
    _, factory = mocked_gemini
    call = parse_call(BATCH / "calls" / "call_6584.txt")
    run = extract_calls([call], tmp_path / "cache", client_factory=factory)
    quote = run.facts_by_call["6584"]["facts"][0]["evidence"][0]["line"]
    assert quote == call.transcript.splitlines()[0]
    assert quote.startswith("Hello, Nikhil bol raha hoon.")
    assert run.extracted_call_ids == ("6584",)


def test_retry_limit_and_unaffected_calls_continue(calls, mocked_gemini, tmp_path, caplog):
    client, factory = mocked_gemini
    sleep = Mock()
    fail, recover, unaffected = calls[:3]
    client.generate.side_effect = [
        *[GeminiFailure(status=503, transient=True) for _ in range(MAX_ATTEMPTS)],
        GeminiFailure(status=429, transient=True), json.dumps(response_for(recover)),
        json.dumps(response_for(unaffected)),
    ]
    run = extract_calls(calls[:3], tmp_path / "cache", client_factory=factory, sleep=sleep)
    assert [item.args[0] for item in client.generate.call_args_list] == [fail] * MAX_ATTEMPTS + [recover, recover, unaffected]
    assert [item.args[0] for item in sleep.call_args_list] == [0.5, 1.0, 0.5]
    assert run.failures == {fail.call_id: "Gemini HTTP 503"}
    assert run.extracted_call_ids == (recover.call_id, unaffected.call_id)
    assert len(list((tmp_path / "cache").glob("*.json"))) == 2
    assert f"Call {fail.call_id} attempt {MAX_ATTEMPTS}/{MAX_ATTEMPTS}: Gemini HTTP 503" in caplog.text


def test_keyless_cache_miss_preserves_outputs_and_existing_cache(calls, mocked_gemini, monkeypatch, tmp_path):
    client, factory = mocked_gemini
    cache, env = tmp_path / "cache", tmp_path / ".env"
    output = tmp_path / "out" / "lead_sheet.csv"
    output.parent.mkdir()
    output.write_bytes(b"existing output\r\n")
    extract_calls(calls[:1], cache, env_file=env, client_factory=factory)
    cache_before = {path.name: path.read_bytes() for path in cache.iterdir()}
    monkeypatch.delenv("GEMINI_API_KEY")
    client.reset_mock()
    factory.reset_mock()
    with pytest.raises(MissingGeminiKey, match=f"GEMINI_API_KEY is required for uncached calls: {calls[1].call_id}"):
        extract_calls(calls[:2], cache, env_file=env, client_factory=factory)
    factory.assert_not_called()
    client.generate.assert_not_called()
    assert output.read_bytes() == b"existing output\r\n"
    assert {path.name: path.read_bytes() for path in cache.iterdir()} == cache_before


def test_corrupt_warm_entry_is_revalidated(calls, mocked_gemini, tmp_path, caplog):
    client, factory = mocked_gemini
    cache = tmp_path / "cache"
    extract_calls(calls[:1], cache, client_factory=factory)
    path = next(cache.glob("*.json"))
    entry = json.loads(path.read_text(encoding="utf-8"))
    entry["response"]["summary"]["evidence"][0]["line"] = "Invalid data"
    path.write_text(json.dumps(entry), encoding="utf-8")
    client.reset_mock()
    run = extract_calls(calls[:1], cache, client_factory=factory)
    assert not run.cached_call_ids
    assert run.extracted_call_ids == (calls[0].call_id,)
    assert client.generate.call_count == 1
    assert "ignoring invalid or unreadable cache entry" in caplog.text


def test_dotenv_fallback_and_environment_precedence(calls, mocked_gemini, monkeypatch, tmp_path):
    _, factory = mocked_gemini
    env = tmp_path / ".env"
    env.write_text('export GEMINI_API_KEY="dotenv-test-value" # comment\n', encoding="utf-8")
    extract_calls(calls[:1], tmp_path / "first", env_file=env, client_factory=factory)
    factory.assert_called_once_with("unit-test-value")
    factory.reset_mock()
    monkeypatch.delenv("GEMINI_API_KEY")
    extract_calls(calls[:1], tmp_path / "second", env_file=env, client_factory=factory)
    factory.assert_called_once_with("dotenv-test-value")


def test_rest_request_uses_pinned_model_json_schema_and_transcript_only(monkeypatch):
    call = parse_call(BATCH / "calls" / "call_4189.txt")
    answer = {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(response_for(call))}]}}]}
    transport = Mock(return_value=io.BytesIO(json.dumps(answer).encode()))
    monkeypatch.setattr("gemini_extraction.urlopen", transport)
    assert json.loads(GeminiClient("unit-test-value").generate(call)) == response_for(call)
    request = transport.call_args.args[0]
    assert request.full_url.endswith(f"/models/{MODEL_ID}:generateContent")
    assert request.headers["X-goog-api-key"] == "unit-test-value"
    body = json.loads(request.data)
    config = body["generationConfig"]
    assert config["temperature"] == 0 and config["responseJsonSchema"] == RESPONSE_SCHEMA
    source = json.loads(body["contents"][0]["parts"][0]["text"])
    assert [row["line"] for row in source["transcript"]] == call.transcript.splitlines()
    assert "lead_quality: Warm" not in request.data.decode()


def test_http_failure_omits_remote_body(monkeypatch, calls):
    transport = Mock(side_effect=HTTPError("https://example.test", 503, "secret-reason", {}, io.BytesIO(b"secret-body")))
    monkeypatch.setattr("gemini_extraction.urlopen", transport)
    with pytest.raises(GeminiFailure, match="^Gemini HTTP 503$") as caught:
        GeminiClient("unit-test-value").generate(calls[0])
    assert caught.value.transient
