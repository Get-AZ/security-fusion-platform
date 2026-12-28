from unittest.mock import MagicMock
import pytest

import fusion_engine.consumer as consumer_mod
from fusion_engine.consumer import FusionConsumerConfig, FusionConsumerWorker


def _make_config() -> FusionConsumerConfig:
    return FusionConsumerConfig(
        bootstrap_servers="localhost:9092",
        topic="fusion.events.v1",
        group_id="fusion-worker-test",
    )


def _make_msg(error=None, value: bytes = b"{}") -> MagicMock:
    msg = MagicMock()
    msg.error.return_value = error
    msg.value.return_value = value
    return msg


def test_worker_run_flushes_on_batch_size_and_closes_on_interrupt(monkeypatch):
    repo = MagicMock()
    worker = FusionConsumerWorker(_make_config(), repo=repo)

    m1 = _make_msg(value=b'{"id":1}')
    m2 = _make_msg(value=b'{"id":2}')
    eof_err = MagicMock()
    eof_err.code.return_value = consumer_mod.KafkaError._PARTITION_EOF
    m_eof = _make_msg(error=eof_err)

    fake_consumer = MagicMock()
    fake_consumer.poll.side_effect = [m1, m2, m_eof, KeyboardInterrupt()]

    monkeypatch.setattr(consumer_mod, "Consumer", MagicMock(return_value=fake_consumer))
    flush_calls = []

    def _fake_flush(consumer, buffer):
        flush_calls.append(list(buffer))

    monkeypatch.setattr(worker, "_flush", _fake_flush)

    worker.run(poll_timeout_s=0.01, batch_size=2)

    fake_consumer.subscribe.assert_called_once_with(["fusion.events.v1"])
    assert len(flush_calls) == 1
    assert flush_calls[0] == [m1, m2]
    fake_consumer.close.assert_called_once()


def test_worker_run_flushes_partial_buffer_on_interrupt_and_raises_fatal_error(monkeypatch):
    repo = MagicMock()
    worker = FusionConsumerWorker(_make_config(), repo=repo)

    m1 = _make_msg(value=b'{"id":1}')
    fake_consumer = MagicMock()
    fake_consumer.poll.side_effect = [m1, KeyboardInterrupt()]

    monkeypatch.setattr(consumer_mod, "Consumer", MagicMock(return_value=fake_consumer))
    flush_calls = []
    monkeypatch.setattr(worker, "_flush", lambda c, b: flush_calls.append(list(b)))

    worker.run(poll_timeout_s=0.01, batch_size=10)

    assert flush_calls == [[m1]]
    fake_consumer.close.assert_called_once()

    fatal_err = MagicMock()
    fatal_err.code.return_value = -999
    bad_consumer = MagicMock()
    bad_consumer.poll.return_value = _make_msg(error=fatal_err)
    monkeypatch.setattr(consumer_mod, "Consumer", MagicMock(return_value=bad_consumer))

    with pytest.raises(RuntimeError, match="Kafka consumer error"):
        worker.run(poll_timeout_s=0.01, batch_size=10)
    bad_consumer.close.assert_called_once()
