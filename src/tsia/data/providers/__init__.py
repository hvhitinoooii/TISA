from collections.abc import Iterable
from typing import Protocol

from tsia.domain.models import Fact


class DataProvider(Protocol):
    def records(self) -> Iterable[Fact]: ...
