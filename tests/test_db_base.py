from sqlalchemy import CheckConstraint, Column, ForeignKey, Integer, MetaData, String, Table

from ekho.db.base import NAMING_CONVENTION, Base


def test_the_shared_metadata_follows_the_naming_convention() -> None:
    assert Base.metadata.naming_convention == NAMING_CONVENTION


def test_constraints_and_indexes_get_names_a_migration_can_rely_on() -> None:
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    Table("source", metadata, Column("id", Integer, primary_key=True))
    episode = Table(
        "episode",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("source_id", ForeignKey("source.id")),
        Column("guid", String, unique=True),
        Column("title", String, index=True),
        CheckConstraint("id > 0", name="id_positive"),
    )

    assert sorted(str(constraint.name) for constraint in episode.constraints) == [
        "ck_episode_id_positive",
        "fk_episode_source_id_source",
        "pk_episode",
        "uq_episode_guid",
    ]
    assert [index.name for index in episode.indexes] == ["ix_episode_title"]
