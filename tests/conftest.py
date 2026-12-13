import pytest
import requests
import socket


@pytest.fixture(autouse=True)
def prohibit_network(monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError('Offline tests must not access the network')
    monkeypatch.setattr(requests.sessions.Session, 'request', fail)
    # Also block SDK transports, independently of their HTTP implementation.
    monkeypatch.setattr(socket.socket, 'connect', fail)
    monkeypatch.setattr(socket.socket, 'connect_ex', fail)
