import socket

import pytest

from tests.fake_vlc import FakeVlc


@pytest.fixture
def fake_vlc():
    with FakeVlc() as fv:
        yield fv


@pytest.fixture
def closed_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port
