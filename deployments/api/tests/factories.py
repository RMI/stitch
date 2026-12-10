# pyright: reportUnannotatedClassAttribute=false
from collections.abc import Callable
from polyfactory import Require, Use
from polyfactory.decorators import post_generated
from polyfactory.factories.pydantic_factory import ModelFactory


from stitch.ogsi.model import (
    FacilityResource,
    FacilitySource,
    WasteFacilityBase,
)


EMPTY_FACILITY_BASE = WasteFacilityBase(name=None, country=None)
DEFAULT_FACILITY_BASE = WasteFacilityBase(
    name="Default FacilityBase Name", country="USA"
)

type ResourceCreateFactory = Callable[..., FacilityResource]
type SourceFactory = Callable[..., FacilitySource]


def _construct_str_vals(num: int, attr_: str, parent: str = "WasteFacilityBase"):
    return [f"{parent} {attr_} {i}" for i in range(1, num + 1)]


class FacilityBaseFactory(ModelFactory[WasteFacilityBase]):
    __random_seed__ = 1
    __by_name__ = True
    __allow_none_optionals__ = True
    __randomize_collection_length__ = True
    __min_collection_length__ = 0
    __max_collection_length__ = 3
    __set_as_default_factory_for_type__ = True

    name = Use(
        ModelFactory.__random__.choice,
        _construct_str_vals(3, "name"),
    )
    country = Use(ModelFactory.__random__.choice, ["USA", "CAN", "RUS", "BRA"])
    name_translated = Use(
        ModelFactory.__random__.choice,
        _construct_str_vals(2, "name_translated"),
    )
    operator = Use(
        ModelFactory.__random__.choice,
        _construct_str_vals(3, "operator"),
    )
    owner = Use(
        ModelFactory.__random__.choice,
        _construct_str_vals(3, "owner"),
    )


class ResourceFactory(ModelFactory[FacilityResource]):
    __random_seed__ = 1
    __by_name__ = True
    __allow_none_optionals__ = True
    __randomize_collection_length__ = True
    __min_collection_length__ = 0
    __max_collection_length__ = 5

    source_data = Require()

    @post_generated
    @classmethod
    def repointed_to(cls, id: int | None) -> int | None:
        return None if id is None else cls.__random__.choice([None, 9, 8, 7])

    @post_generated
    @classmethod
    def constituents(cls, id: int | None) -> frozenset[int]:
        if id is None:
            return frozenset()
        length = cls.__random__.randint(0, 5)
        return frozenset(cls.__faker__.random_choices(range(1, id - 1), length=length))

    @post_generated
    @classmethod
    def provenance(cls):
        return {}
