from unittest.mock import MagicMock

from fusion_engine.consumer import FusionConsumerConfig, FusionConsumerWorker


def _make_worker() -> tuple[FusionConsumerWorker, MagicMock]:
    repo = MagicMock()
    config = FusionConsumerConfig(
        bootstrap_servers="localhost:9092",
        topic="fusion.events.v1",
        group_id="fusion-worker-test",
    )
    return FusionConsumerWorker(config, repo=repo), repo


def test_flush_processes_non_null_payloads_and_commits_synchronously():
    worker, _ = _make_worker()
    worker.process_batch = MagicMock(return_value=2)

    m1 = MagicMock()
    m1.value.return_value = b'{"id":1}'
    m_none = MagicMock()
    m_none.value.return_value = None
    m2 = MagicMock()
    m2.value.return_value = b'{"id":2}'

    consumer = MagicMock()
    worker._flush(consumer, [m1, m_none, m2])

    worker.process_batch.assert_called_once_with([b'{"id":1}', b'{"id":2}'])
    consumer.commit.assert_called_once_with(asynchronous=False)


def test_flush_skips_process_batch_when_all_values_none_and_still_commits():
    worker, _ = _make_worker()
    worker.process_batch = MagicMock()

    m_none = MagicMock()
    m_none.value.return_value = None
    consumer = MagicMock()

    worker._flush(consumer, [m_none])

    worker.process_batch.assert_not_called()
    consumer.commit.assert_called_once_with(asynchronous=False)
