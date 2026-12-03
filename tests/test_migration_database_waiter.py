from unittest.mock import MagicMock, Mock

from sqlalchemy.exc import OperationalError

from app import wait_for_migration_database as waiter


def test_rejects_unencoded_password_without_opening_a_connection(monkeypatch, capsys):
    monkeypatch.setenv('DATABASE_URL', 'postgresql+psycopg://user:example@secret@db/tutor')
    connect = Mock()
    monkeypatch.setattr(waiter, 'create_engine', connect)

    assert waiter.main() == 1

    connect.assert_not_called()
    assert capsys.readouterr().err == 'Migration URL password must be percent-encoded\n'


def test_retries_then_checks_connection_with_select_one(monkeypatch):
    url = 'postgresql+psycopg://user:example%40secret@db/tutor'
    monkeypatch.setenv('DATABASE_URL', url)
    engine = MagicMock()
    session = engine.connect.return_value
    engine.connect.side_effect = [OperationalError(None, None, Exception('not ready')), session]
    create_engine = Mock(return_value=engine)
    monkeypatch.setattr(waiter, 'create_engine', create_engine)
    delay = Mock()
    monkeypatch.setattr(waiter, 'sleep', delay)

    assert waiter.main() == 0

    create_engine.assert_called_once_with(url, connect_args={'connect_timeout': 3})
    assert engine.connect.call_count == 2
    delay.assert_called_once_with(3)
    query, = session.__enter__.return_value.execute.call_args.args
    assert str(query) == 'SELECT 1'


def test_times_out_without_logging_connection_details(monkeypatch, capsys):
    monkeypatch.setenv('DATABASE_URL', 'postgresql+psycopg://user:example@db/tutor')
    engine = Mock()
    engine.connect.side_effect = OperationalError(None, None, Exception('private connection details'))
    monkeypatch.setattr(waiter, 'create_engine', Mock(return_value=engine))
    monkeypatch.setattr(waiter, 'monotonic', Mock(side_effect=[0, 0, 119, 120]))
    delay = Mock()
    monkeypatch.setattr(waiter, 'sleep', delay)

    assert waiter.main() == 1

    delay.assert_called_once_with(1)
    assert capsys.readouterr().err == 'Migration database connection unavailable: OperationalError\n'
