"""Tell what a cache does when it is full: which keys it removes, or that it removes none."""

import re

from .facts import Fact, get, line_at
from .values import is_known, refs

SETTING = "maxmemory-policy"
"""What Redis and Valkey call it, wherever it is written."""

DEFAULT = "volatile-lru"
"""What ElastiCache and Memorystore do when no file says anything."""

DEFAULTS = {
    "ElastiCache": "https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/ParameterGroups.Engine.html",
    "Memorystore": "https://docs.cloud.google.com/memorystore/docs/redis/supported-redis-configurations",
}
"""Where each cloud writes that down, by what `parts.Part` calls the cache."""

BY_ITSELF = ", the default"
"""What a fact ends with when no file says it."""

ABOUT = "When full"
"""What the fact is about."""

OPTION = re.compile(rf"--{SETTING}[\s=]+([\w-]+)")
"""How a container's command says it."""


def when_full(type_, config, by_address):
    """
    Read what a cache made with Terraform does when it is full.

    Parameters
    ----------
    type_ : str
        The type of the resource.
    config : values.Config
        Its settings.
    by_address : dict of str to modules.Resource
        Everything that is deployed. The setting of ElastiCache is in a parameter group of its own.

    Returns
    -------
    facts.Fact or None
        The policy, and where it is written. None when it isn't known, and for a cache without such a setting.
    """
    if type_ == "google_redis_instance":
        return _in_map(config, "redis_configs", True)
    if type_ == "google_memorystore_instance":
        return _in_map(config, "engine_configs", False)
    if type_ == "google_redis_cluster":
        return _in_map(config, "redis_configs", False)
    if type_ == "module":
        return _in_list(config, "parameters", False) or _in_map(config, "redis_configs", False)
    if type_ == "aws_elasticache_replication_group" or type_ == "aws_elasticache_cluster" and _is_redis(config):
        return _in_group(config, by_address)
    return None


def in_command(command, at):
    """
    Read what a cache in a container does when it is full.

    Parameters
    ----------
    command : object
        What is run: a text or a list.
    at : tuple of (str, int)
        The file and the line where it is written.

    Returns
    -------
    facts.Fact or None
        The policy. None when the command doesn't say it, or sets no limit, since the cache is then never full.
    """
    said = " ".join(word for word in command if isinstance(word, str)) if isinstance(command, list) else command
    found = OPTION.search(said) if isinstance(said, str) and re.search(r"--maxmemory[\s=]", said) else None
    return Fact(ABOUT, found[1], *at) if found else None


def _is_redis(config):
    """
    Tell whether an ElastiCache cluster has such a setting, and is one of its own.

    Parameters
    ----------
    config : values.Config
        Its settings.

    Returns
    -------
    bool
        False for Memcached, for an engine that isn't known, and for a copy in a replication group, which follows the group.
    """
    return config.get("engine") in ("redis", "valkey") and "replication_group_id" not in config


def _in_group(config, by_address):
    """
    Read the policy of an ElastiCache cluster from its parameter group.

    Parameters
    ----------
    config : values.Config
        The settings of the cluster.
    by_address : dict of str to modules.Resource
        Everything that is deployed.

    Returns
    -------
    facts.Fact or None
        The policy. None when the group is made elsewhere.
    """
    name = config.get("parameter_group_name")
    if name is None:
        return Fact(ABOUT, DEFAULT + BY_ITSELF, *config.at)
    if isinstance(name, str) and name.startswith("default."):
        return Fact(ABOUT, DEFAULT + BY_ITSELF, *line_at(config, "parameter_group_name"))
    groups = [by_address[ref.address] for ref in refs(name) if ref.address in by_address]
    groups = groups or [one for one in by_address.values() if isinstance(name, str) and one.config.get("name") == name]
    groups = [one for one in groups if one.type == "aws_elasticache_parameter_group" and one.made]
    return _in_list(groups[0].config, "parameter", True) if len(groups) == 1 else None


def _in_list(config, key, by_itself):
    """
    Read the policy from a list of names and values.

    Parameters
    ----------
    config : values.Config
        The settings that hold the list.
    key : str
        Its name.
    by_itself : bool
        Whether it is known what the cache does when the list doesn't say.

    Returns
    -------
    facts.Fact or None
        The policy.
    """
    items = config.get(key) or []
    if not isinstance(items, list) or not all(isinstance(item, dict) and is_known(item.get("name")) for item in items):
        return None
    for at, item in enumerate(items):
        if item.get("name") == SETTING:
            said = item.get("value")
            return Fact(ABOUT, said, *line_at(config, f"{key}.{at}.value")) if isinstance(said, str) else None
    return Fact(ABOUT, DEFAULT + BY_ITSELF, *config.at) if by_itself else None


def _in_map(config, key, by_itself):
    """
    Read the policy from settings by name, as Google Cloud has them.

    Parameters
    ----------
    config : values.Config
        The settings of the cache.
    key : str
        The setting that holds them.
    by_itself : bool
        As for `_in_list`.

    Returns
    -------
    facts.Fact or None
        The policy.
    """
    said = get(config, key)
    if said is not None and not (isinstance(said, dict) and all(isinstance(name, str) for name in said)):
        return None
    if said and SETTING in said:
        policy = said[SETTING]
        return Fact(ABOUT, policy, *line_at(config, f"{key}.{SETTING}")) if isinstance(policy, str) else None
    return Fact(ABOUT, DEFAULT + BY_ITSELF, *config.at) if by_itself else None
