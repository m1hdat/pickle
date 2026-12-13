import pytest
import requests


@pytest.fixture(autouse=True)
def prohibit_network(monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError('Offline tests must not access the network')
    monkeypatch.setattr(requests.sessions.Session, 'request', fail)
