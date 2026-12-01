import pytest

from fasit.build import build, load


@pytest.fixture(scope="session")
def test_set():
    return load()


@pytest.fixture(scope="session")
def generated():
    return build()
