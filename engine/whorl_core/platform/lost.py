"""Find the databases, buckets and queues that a change would delete, or make again without what is in them."""

import re
from typing import NamedTuple

from .facts import get, line_at, say
from .parts import Part
from .sorts import STORES
from .values import Text, is_known

KEEPS = (*STORES, "queue", "topic")
"""Sorts whose loss can't be taken back."""

ALIKE = 0.5
"""How much of two platforms has to be the same for one to be the other in a new folder."""

FIRST = re.compile(r"\[0\]")
"""Terraform itself moves a resource that gets a ``count`` to its first copy, and back."""

KEY = re.compile(r"\[[^\]]*\]")
"""Which copy of a resource an address means."""

NETWORK = ("subnet_group_name", "db_subnet_group_name", "network_type", "port")
"""Settings of where a store is on the network."""

SECRET = ("storage_encrypted", "kms_key_id", "encrypted", "at_rest_encryption_enabled", "transit_encryption_enabled", "kms_key_arn")
"""Settings of how a store is encrypted."""

REPLACES = {
    "aws_db_instance": ("engine", "db_name", "username", "availability_zone", "character_set_name", "timezone", *SECRET[:2]),
    "aws_rds_cluster": ("cluster_identifier", "engine", "engine_mode", "database_name", "master_username", NETWORK[1], *SECRET[:2]),
    "aws_docdb_cluster": ("cluster_identifier", "engine", "master_username", "port", NETWORK[1], *SECRET[:2]),
    "aws_neptune_cluster": (
        "cluster_identifier",
        "engine",
        "port",
        "neptune_subnet_group_name",
        "storage_encrypted",
        "kms_key_arn",
    ),
    "aws_redshift_cluster": ("cluster_identifier", "master_username", "cluster_subnet_group_name"),
    "aws_dynamodb_table": ("name", "hash_key", "range_key", "local_secondary_index"),
    "aws_elasticache_cluster": ("cluster_id", "engine", "availability_zone", "transit_encryption_enabled", *NETWORK),
    "aws_elasticache_replication_group": ("replication_group_id", "at_rest_encryption_enabled", "kms_key_id", *NETWORK),
    "aws_elasticache_serverless_cache": ("name", "kms_key_id", "network_type", "subnet_ids"),
    "aws_memorydb_cluster": ("name", "tls_enabled", "kms_key_arn", "data_tiering", *NETWORK),
    "aws_opensearch_domain": ("domain_name",),
    "aws_elasticsearch_domain": ("domain_name",),
    "aws_s3_bucket": ("bucket", "bucket_prefix", "bucket_namespace"),
    "aws_efs_file_system": ("creation_token", "performance_mode", "availability_zone_name", "encrypted", "kms_key_id"),
    "aws_sqs_queue": ("name", "name_prefix", "fifo_queue"),
    "aws_mq_broker": ("broker_name", "engine_type", "deployment_mode", "subnet_ids", "publicly_accessible"),
    "aws_msk_cluster": ("cluster_name",),
    "aws_kinesis_stream": ("name",),
    "aws_batch_job_queue": ("name",),
    "aws_sns_topic": ("name", "name_prefix", "fifo_topic"),
    "aws_cloudwatch_event_bus": ("name",),
    "aws_kinesis_firehose_delivery_stream": ("name", "destination"),
    "google_sql_database_instance": ("name", "region", "encryption_key_name", "project"),
    "google_alloydb_cluster": ("cluster_id", "location", "project"),
    "google_spanner_instance": ("name", "config", "project"),
    "google_firestore_database": ("name", "location_id", "database_edition", "project"),
    "google_bigtable_instance": ("name", "project"),
    "google_redis_instance": ("name", "region", "tier", "connect_mode", "transit_encryption_mode", "authorized_network", "project"),
    "google_redis_cluster": ("name", "region", "transit_encryption_mode", "project"),
    "google_memorystore_instance": ("instance_id", "location", "mode", "kms_key", "transit_encryption_mode", "project"),
    "google_memcache_instance": ("name", "region", "zones", "authorized_network", "project"),
    "google_storage_bucket": ("name", "location", "hierarchical_namespace", "enable_object_retention", "project"),
    "google_filestore_instance": ("name", "location", "zone", "tier", "protocol", "kms_key_name", "project"),
    "google_pubsub_topic": ("name", "project"),
    "google_cloud_tasks_queue": ("name", "location", "project"),
}
"""
The settings that Terraform can't change on what is there, by type. It deletes the resource and makes a new one. They are those with
``ForceNew`` in the source of the two providers, as it was on 26 December 2026.
"""


class Lost(NamedTuple):
    """
    Something that a change would take away with what is in it.

    Attributes
    ----------
    part : parts.Part
        It, as it was before.
    how : str
        ``deleted`` or ``replaced``.
    why : str
        The reason, in words.
    file : str
        The file that says so. For what is deleted, the one it was in.
    line : int
        The line.
    """

    part: Part
    how: str
    why: str
    file: str
    line: int


def lost(before, after):
    """
    Compare what an app is deployed on before and after a change.

    Parameters
    ----------
    before, after : list of find.Platform
        From `find.platforms`.

    Returns
    -------
    list of Lost
        What would be deleted or replaced, in the order of the files before.
    """
    found = []
    for old in before:
        new = _same(old, before, after)
        there = {_plain(part.address): part for part in new.parts if part.made} if new else {}
        for part in old.parts:
            if part.sort not in KEEPS or not part.made:
                continue
            address = _now(part.address, new.renamed if new else ())
            if address and address not in there:
                found.append(Lost(part, "deleted", "it is no longer in the files", part.file, part.line))
            elif address and (why := _replaced(part, there[address])):
                found.append(Lost(part, "replaced", *why))
    return found


def _same(old, before, after):
    """
    Find what a platform is after the change.

    Parameters
    ----------
    old : find.Platform
        The platform.
    before, after : list of find.Platform
        All of them.

    Returns
    -------
    find.Platform or None
        The one in the same folder. When there is none, one in a new folder that has most of its parts.
    """
    places = {(one.by, one.folder) for one in before} | {(one.by, folder) for one in before for folder in one.also}
    for one in after:
        if one.by == old.by and old.folder in (one.folder, *one.also):
            return one
    own = {_plain(part.address) for part in old.parts}
    for one in after:
        theirs = {_plain(part.address) for part in one.parts}
        if one.by == old.by and (one.by, one.folder) not in places and len(own & theirs) >= ALIKE * len(own):
            return one
    return None


def _plain(address):
    """
    Write an address in the way that all its forms share.

    Parameters
    ----------
    address : str
        The address.

    Returns
    -------
    str
        It, without the number of a first copy.
    """
    return FIRST.sub("", address)


def _now(address, renamed):
    """
    Follow an address through the ``moved`` blocks.

    Parameters
    ----------
    address : str
        What it was.
    renamed : tuple of (str, str)
        The old and the new addresses.

    Returns
    -------
    str
        What it is now. Empty for what is let go of but not deleted.
    """
    now = _plain(address)
    for _ in renamed:  # one can follow another
        for old, new in renamed:
            old, new = _plain(old), _plain(new)
            if now == old or now.startswith((f"{old}.", f"{old}[")):
                now = new + now[len(old) :] if new else ""
    return now


def _replaced(before, after):
    """
    Tell whether a change makes a resource anew.

    Parameters
    ----------
    before, after : parts.Part
        The resource.

    Returns
    -------
    tuple of (str, str, int) or None
        Why, with the file and the line. None when it stays, and when it isn't sure.
    """
    kind = KEY.sub("", before.address).split(".")[-2:][0]
    for setting in REPLACES.get(kind, ()):
        old, new = get(before.config, setting), get(after.config, setting)
        if _differs(setting, old, new):
            said = [f"“{say(one)}”" if say(one) else "nothing" for one in (old, new)]
            words = f"changes from {said[0]} to {said[1]}" if said[0] != said[1] else "changes"
            return f"`{setting}` {words}", *line_at(after.config, setting)
    return None


def _differs(setting, old, new):
    """
    Tell whether two values are surely not the same.

    Parameters
    ----------
    setting : str
        What they are for.
    old, new : object
        The values. None when it isn't set.

    Returns
    -------
    bool
        Whether both are known and differ, or have a beginning or an end that can't be the same. One that wasn't set counts only
        where that means no.
    """
    if old == new:
        return False
    if old is None or new is None:
        return (new or old) is True or setting == "range_key"
    if is_known(old) and is_known(new):
        return True
    if not all(isinstance(one, (str, Text)) for one in (old, new)):
        return False
    (first, last), (new_first, new_last) = _ends(old), _ends(new)
    return not (first.startswith(new_first) or new_first.startswith(first)) or not (
        last.endswith(new_last) or new_last.endswith(last)
    )


def _ends(value):
    """
    Take what is known at both ends of a text.

    Parameters
    ----------
    value : str or values.Text
        The text.

    Returns
    -------
    tuple of (str, str)
        The beginning, up to the first part that isn't known, and the end after the last one.
    """
    parts = (value,) if isinstance(value, str) else value.parts
    return tuple(one if isinstance(one, str) else "" for one in (parts[0], parts[-1]))
