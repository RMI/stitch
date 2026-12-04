from __future__ import annotations
from queue import Queue
from collections.abc import Callable, Generator, Iterator
from urllib3.util.ssl_ import attr
from collections import defaultdict

from datetime import datetime
from dataclasses import dataclass, field
from typing import Literal, ClassVar, NamedTuple, cast, Mapping
from uuid import UUID
from pydantic import BaseModel, JsonValue, ConfigDict

type TSrcKey = Literal["wm", "cc", "gem", "llm", "bc", "nor", "alb", "rmi"]


class SourceRecord(BaseModel):
    record_id: str | None = None
    run_id: str | None = None
    observed_at: datetime
    producer: str
    payload: JsonValue


@dataclass(frozen=True)
class SourceWrapper[T: BaseModel]:
    source: TSrcKey
    entity: T
    source_record: SourceRecord

    model_config: ClassVar[ConfigDict] = ConfigDict(
        from_attributes=True, extra="ignore"
    )


type Priority = int


class SourceProvenance[TAttr: str](NamedTuple):
    attr: TAttr
    priority: int


class SourceProvenanceHeterogeneous[TResAttr: str, TSrcAttr: str](NamedTuple):
    res_attr: TResAttr
    src_attr: TSrcAttr
    priority: Priority


type SourceProv = dict[str, tuple[Priority, str]]


@dataclass(frozen=True)
class ResourceNode[TSrc: BaseModel, TAttr: str]:
    class Adjancency(NamedTuple):
        in_: tuple[tuple[UUID, ResourceNode[TSrc, TAttr]], ...]
        out: tuple[tuple[UUID, ResourceNode[TSrc, TAttr]], ...]

    source: TSrc
    adjancency: Adjancency

    def children(self) -> Iterator[tuple[UUID, ResourceNode[TSrc, TAttr]]]:
        yield from ((id_, rn) for id_, rn in self.adjancency.in_)


@dataclass(frozen=True)
class Resource[TSrc: BaseModel, TAttr: str]:
    id_: UUID
    root: ResourceNode[TSrc, TAttr]
    provenance: dict[TAttr, tuple[tuple[Priority, UUID], ...]]

    def _subtree_bfs(self) -> Iterator[tuple[UUID, ResourceNode[TSrc, TAttr]]]:
        _queue: Queue[tuple[UUID, ResourceNode[TSrc, TAttr]]] = Queue()
        _queue.put_nowait((self.id_, self.root))
        _seen = set([self.id_])
        while not _queue.empty():
            id_, node = _queue.get()
            if id_ in _seen:
                continue
            (_queue.put(i) for i in node.children())
            yield (id_, node)

    @property
    def sources(self) -> Mapping[UUID, TSrc]:
        _sources: dict[UUID, TSrc] = {}
        _to_search: Queue[tuple[UUID, ResourceNode[TSrc, TAttr]]] = Queue()
        (_to_search.put_nowait(i) for i in self.root.children())
        while not _to_search.empty():
            ref, node = _to_search.get()
            if ref in _sources:
                continue

            _sources[ref] = node.source

            for item in node.children():
                _to_search.put(item)

        return _sources

    @property
    def entity(self) -> TSrc:
        src_dict = {id_: m.model_dump() for id_, m in self.sources.items()}
        kw = {}
        for attr_, priorities in self.provenance.items():
            _, id_ = sorted(priorities, key=lambda x: x[0])[0]
            kw[attr_] = src_dict[id_][attr_]
        return self.root.source.model_construct(**kw)


type NonEmptyTuple[T] = tuple[T, *tuple[T, ...]]


class ResourceGraph[TSrc: BaseModel, TAttr: str]:
    __stitch_source_model__: type[TSrc]

    sources: dict[UUID, SourceWrapper[TSrc]]
    adjacency: dict[UUID, tuple[UUID, ...]]
    attr_priority: dict[TAttr, NonEmptyTuple[UUID,]]

    @property
    def entity(self) -> TSrc:
        StitchModel = self.__stitch_source_model__
        kwargs = {attr_: refs[0] for attr_, refs in self.attr_priority.items()}
        return StitchModel(**kwargs)


class MySrc(BaseModel):
    name: str
    lat: float
    lon: float
    basin: str
    production: float


class SrcPriorityRef(NamedTuple):
    priority: Priority
    uuid: UUID
    src_attr: str
