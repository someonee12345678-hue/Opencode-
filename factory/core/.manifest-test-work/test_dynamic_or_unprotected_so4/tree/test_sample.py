import pytest
@pytest.mark.parametrize('x', make_values())
def test_value(x):
    assert x
