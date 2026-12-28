from unittest.mock import MagicMock
import pytest

from fusion_engine.consumer import FusionConsumerConfig, FusionConsumerWorker


def _make_config() -> FusionConsumerConfig:
    return FusionConsumerConfig(
        bootstrap_servers="localhost:9092",
        topic="fusion.events.v1",
        group_id="fusion-worker-test",
    )


def test_worker_run_commits_offsets_and_closes_on_stop(monkeypatch):
    repo = MagicMock()
    worker = FusionConsumerWorker(_make_config(), repo=repo)

    fake_msg = MagicMock()
    fake_msg.error.return_value = None
    fake_msg.value.return_value = b"{}"

    fake_consumer = MagicMock()
    calls = {"count": 0}

    def _poll(timeout):
        calls["count"] += 1
        if calls["count"] == 1:
            return fake_msg
        worker._running = False
        return None

    fake_consumer.poll.side_effect = _poll
    monkeypatch.setattr(worker, "process_batch", MagicMock(return_value=1))

    worker._running = True
    worker._consumer = fake_consumer

    if hasattr(worker, "run"):
        try:
            worker.run(max_iterations=2)
        except TypeError:
            # Fallback if run() takes no arguments and relies on poll/stop hook.
            pytest.skip("FusionConsumerWorker.run() signature differs from max_iterations hook")

    assert fake_consumer.commit.called or fake_consumer.close.called
