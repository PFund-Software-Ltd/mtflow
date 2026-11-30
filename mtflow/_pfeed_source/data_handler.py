from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import polars as pl
    from pfeed.io.base_io import DatasetKey, Partition

    from mtflow._pfeed_source.data_model import MTFlowTrackingDataModel

from pfeed.base.data_handler import BaseDataHandler, BaseDataMetadata


class MTFlowTrackingDataHandler(
    BaseDataHandler['MTFlowTrackingDataModel', BaseDataMetadata]
):
    '''Persists mtflow's tracking data (e.g. run records) through a SqlIO.'''

    Metadata = BaseDataMetadata

    def _create_dataset_key(self) -> DatasetKey:
        raise NotImplementedError

    def _validate_schema(self, df: pl.DataFrame) -> pl.DataFrame:
        raise NotImplementedError

    def write_batch(self, data: pl.DataFrame | bytes) -> None:
        raise NotImplementedError

    def read(self) -> tuple[pl.LazyFrame | bytes | None, dict[Partition, BaseDataMetadata]]:
        raise NotImplementedError


# @staticmethod
# def _create_registry_path(
#     *,
#     data_path: FilePath,
#     component_type: ComponentType,
#     component_id: str,
#     version: str
# ) -> FilePath:
#     return data_path / "registry" / component_type.value / component_id / version
