from typing import get_origin
from typing import Annotated

from deps.decorators import depends


@depends
class Thing:

    def __init__(self, value: int = 0):
        self.value = value


def test_isinstance_against_annotated_alias():
    assert isinstance(Thing(), Thing)
    assert not isinstance(42, Thing)
    assert not isinstance("Thing", Thing)


def test_issubclass_against_annotated_alias():
    assert issubclass(Thing, Thing)
    assert not issubclass(int, Thing)


def test_name_and_qualname_forwarded_to_origin():
    assert Thing.__name__ == "Thing"
    assert Thing.__qualname__ == "Thing"


def test_copy_preserves_isinstance_support():
    import copy

    for cloned in (copy.copy(Thing), copy.deepcopy(Thing)):
        assert type(cloned) is type(Thing)
        assert isinstance(Thing(), cloned)
        assert not isinstance(42, cloned)


def test_still_recognized_as_annotated():
    origin = get_origin(Thing)
    assert origin is Annotated
    assert len(Thing.__metadata__) == 1