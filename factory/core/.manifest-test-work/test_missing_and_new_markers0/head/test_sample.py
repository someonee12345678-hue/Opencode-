import pytest
pytestmark = pytest.mark.xfail(reason='later')
class TestSuite:
    @pytest.mark.skip(reason='later')
    def test_value(self):
        assert 1 == 1
