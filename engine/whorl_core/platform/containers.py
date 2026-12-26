"""What runs on a part of the platform: its image, its ports, its settings and its command."""

from typing import NamedTuple

from .values import Config, Unknown, read_json

BY_TYPE = {
    "google_cloud_run_v2_service": ("template", "containers"),
    "google_cloud_run_service": ("template", "spec", "containers"),
    "google_cloud_run_v2_job": ("template", "template", "containers"),
    **{
        f"kubernetes_{name}{version}": ("spec", "template", "spec", "container")
        for name in ("deployment", "stateful_set", "daemonset", "daemon_set", "job")
        for version in ("", "_v1")
    },
    "kubernetes_cron_job": ("spec", "job_template", "spec", "template", "spec", "container"),
    "kubernetes_cron_job_v1": ("spec", "job_template", "spec", "template", "spec", "container"),
}
"""The way to the containers in the settings of each type."""


class Setting(NamedTuple):
    """
    A setting that code can read while it runs.

    Attributes
    ----------
    name : str
        Its name, such as ``DATABASE_URL``.
    value : object
        What it says, as `evaluate` gives it.
    secret : bool
        Whether it comes from a place for secrets.
    """

    name: str
    value: object
    secret: bool


class Container(NamedTuple):
    """
    A program that is started somewhere.

    Attributes
    ----------
    name : str
        Its name there. Often empty.
    image : object
        The image it is made from, or the archive with its code. None when it isn't said.
    ports : tuple of int
        The ports it listens on, as far as they are known.
    settings : tuple of Setting
        What it is told.
    command : object
        What is run instead of the image's own command. None for that one.
    whole : bool
        Whether `settings` has all of them. False when a part of the list isn't known.
    built : str
        The Dockerfile it is built from, when these files name it.
    """

    name: str
    image: object
    ports: tuple
    settings: tuple
    command: object
    whole: bool
    built: str = ""


def containers_of(type_, config):
    """
    Read what runs on a part.

    Parameters
    ----------
    type_ : str
        The type of the resource.
    config : values.Config
        Its settings. For an ECS service, those of its task.

    Returns
    -------
    tuple of Container
        One for most. Empty when it runs nothing of the app's own.
    """
    if type_ in ("aws_ecs_service", "aws_ecs_task_definition"):
        said = read_json(config.get("container_definitions"))
        return tuple(_from_ecs(one) for one in said if isinstance(one, dict)) if isinstance(said, list) else ()
    if type_ == "aws_batch_job_definition":
        said = read_json(config.get("container_properties"))
        return (_from_ecs(said),) if isinstance(said, dict) else ()
    if type_ in BY_TYPE:
        blocks = [config]
        for step in BY_TYPE[type_]:
            blocks = [inner for block in blocks for inner in block.get(step) or ()]
        return tuple(_from_run(block) for block in blocks)
    if type_ in OTHERS:
        return (OTHERS[type_](config),)
    return ()


def _first(config, *way):
    """
    Go into blocks.

    Parameters
    ----------
    config : dict
        The settings.
    *way : str
        The names of the blocks, from the outside in.

    Returns
    -------
    dict
        The settings of the first block there. Empty when there is none.
    """
    for step in way:
        inside = config.get(step)
        config = inside[0] if isinstance(inside, list) and inside else inside
        if not isinstance(config, dict):
            return Config(("", 0))
    return config


def _ports(*said):
    """
    Keep the ports that are known.

    Parameters
    ----------
    *said : object
        What the files say.

    Returns
    -------
    tuple of int
        The ports.
    """
    return tuple(int(port) for port in said if isinstance(port, (int, str)) and str(port).isdigit())


def _pairs(said, secret=False):
    """
    Read settings written as a map.

    Parameters
    ----------
    said : object
        The map.
    secret : bool, optional
        Whether its values come from a place for secrets.

    Returns
    -------
    settings : list of Setting
        One for each name.
    whole : bool
        Whether all names are known.
    """
    if not isinstance(said, dict):
        return [], said is None
    names = [name for name in said if isinstance(name, str)]
    return [Setting(name, said[name], secret) for name in names], len(names) == len(said)


def _from_ecs(one):
    """
    Read a container of an ECS task.

    Parameters
    ----------
    one : dict
        What ``container_definitions`` says about it.

    Returns
    -------
    Container
        The container.
    """
    settings, whole = [], not one.get("environmentFiles")  # a file in a bucket, which is never opened
    for key, secret in (("environment", False), ("secrets", True)):
        items = one.get(key)
        for item in items if isinstance(items, list) else [items] if items else ():
            name = item.get("name") if isinstance(item, dict) else None
            if isinstance(name, str):
                settings.append(Setting(name, item.get("value", item.get("valueFrom")), secret))
            else:
                whole = False
    ports = [port.get("containerPort") for port in one.get("portMappings") or () if isinstance(port, dict)]
    name = one.get("name")
    return Container(
        name if isinstance(name, str) else "", one.get("image"), _ports(*ports), tuple(settings), one.get("command"), whole
    )


def _from_run(block):
    """
    Read a container of Cloud Run, or of Kubernetes as Terraform writes it.

    Parameters
    ----------
    block : values.Config
        The ``containers`` or ``container`` block.

    Returns
    -------
    Container
        The container.
    """
    settings, whole = [], True
    for item in block.get("env") or ():
        source = item.get("value_source") or item.get("value_from")
        if isinstance(item.get("name"), str):
            settings.append(Setting(item["name"], source if source else item.get("value"), bool(source)))
        else:
            whole = False
    ports = _ports(*(port.get("container_port") for port in block.get("ports") or block.get("port") or ()))
    name = block.get("name")
    return Container(
        name if isinstance(name, str) else "",
        block.get("image"),
        ports,
        tuple(settings),
        block.get("args") or block.get("command"),
        whole,
    )


def _from_lambda(config):
    """
    Read a Lambda function.

    Parameters
    ----------
    config : values.Config
        Its settings.

    Returns
    -------
    Container
        Its code: an image, or else the archive.
    """
    settings, whole = _pairs(_first(config, "environment").get("variables"))
    code = next((config[key] for key in ("image_uri", "filename", "s3_key") if config.get(key) is not None), None)
    return Container("", code, (), tuple(settings), config.get("handler"), whole)


def _from_app_runner(config):
    """
    Read an App Runner service.

    Parameters
    ----------
    config : values.Config
        Its settings.

    Returns
    -------
    Container
        Its image, or the repository it is built from.
    """
    source = _first(config, "source_configuration")
    image, about = _first(source, "image_repository"), _first(source, "image_repository", "image_configuration")
    plain, all_plain = _pairs(about.get("runtime_environment_variables"))
    secret, all_secret = _pairs(about.get("runtime_environment_secrets"), secret=True)
    code = image.get("image_identifier") or _first(source, "code_repository").get("repository_url")
    return Container("", code, _ports(about.get("port")), (*plain, *secret), about.get("start_command"), all_plain and all_secret)


def _from_function(config):
    """
    Read a Google Cloud function.

    Parameters
    ----------
    config : values.Config
        Its settings, of the first or the second generation.

    Returns
    -------
    Container
        Its code, by the archive it is uploaded in.
    """
    build, service = _first(config, "build_config"), _first(config, "service_config")
    settings, whole = _pairs(service.get("environment_variables", config.get("environment_variables")))
    for block in service.get("secret_environment_variables") or config.get("secret_environment_variables") or ():
        if isinstance(block.get("key"), str):
            settings.append(Setting(block["key"], block.get("secret"), True))
        else:
            whole = False
    code = _first(build, "source", "storage_source").get("object", config.get("source_archive_object"))
    return Container("", code, (), tuple(settings), build.get("entry_point", config.get("entry_point")), whole)


def _from_machine(config):
    """
    Read what is started on a computer of its own.

    Parameters
    ----------
    config : values.Config
        Its settings.

    Returns
    -------
    Container
        The system it starts with. What is run on it isn't known.
    """
    return Container("", config.get("ami"), (), (), config.get("user_data", config.get("metadata_startup_script")), False)


def _from_module(config):
    """
    Read what a module from a registry runs, by the names such modules often use.

    Parameters
    ----------
    config : values.Config
        What the module is handed.

    Returns
    -------
    Container
        What can be told from that.
    """
    if "source_configuration" in config:
        return _from_app_runner(config)
    image = next(
        (
            config[key]
            for key in ("image", "image_uri", "container_image", "source_path", "filename")
            if config.get(key) is not None
        ),
        None,
    )
    said = next(
        (config[key] for key in ("environment_variables", "env_vars", "environment") if isinstance(config.get(key), dict)),
        Unknown(),
    )
    settings, whole = _pairs(said)
    return Container("", image, _ports(config.get("container_port")), tuple(settings), config.get("handler"), whole)


OTHERS = {
    "aws_lambda_function": _from_lambda, "aws_apprunner_service": _from_app_runner,
    "google_cloudfunctions2_function": _from_function,
    "google_cloudfunctions_function": _from_function, "aws_instance": _from_machine, "google_compute_instance": _from_machine,
    "module": _from_module,
}  # fmt: skip
"""What reads each other type."""
