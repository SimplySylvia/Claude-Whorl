"""Tests for `whorl_core.platform.lost`: what a change to the deploy files would delete or make again."""

import pytest

from whorl_core.platform.find import platforms
from whorl_core.platform.lost import KEEPS, REPLACES, lost
from whorl_core.platform.parts import CLOUDS

APP = 'resource "aws_lambda_function" "app" {}\nresource "aws_lambda_function" "other" {}\n'
"""A platform needs something that runs."""


def losses(before, after):
    """
    List what a change loses.

    Parameters
    ----------
    before, after : str or dict of str to str
        What ``main.tf`` holds, or the files by path.

    Returns
    -------
    list of str
        For each, its name, how and why, and the line.
    """
    both = [platforms({"main.tf": APP + one} if isinstance(one, str) else one) for one in (before, after)]
    return [f"{one.part.name} {one.how}: {one.why} at {one.file}:{one.line}" for one in lost(*both)]


def store(more="", name="orders", type_="aws_db_instance"):
    """
    Write a store.

    Parameters
    ----------
    more : str, optional
        Its settings.
    name : str, optional
        Its name in the files.
    type_ : str, optional
        Its type.

    Returns
    -------
    str
        The resource, with the settings from its second line on.
    """
    return f'resource "{type_}" "{name}" {{\n  {more}\n}}\n'


def test_a_store_that_is_no_longer_there():
    assert losses(store(), "") == ["orders deleted: it is no longer in the files at main.tf:3"]
    assert losses(store(type_="aws_cloudwatch_dashboard"), "") == []


@pytest.mark.parametrize(("type_", "before", "after", "why"), [
    ("aws_db_instance", 'engine = "postgres"', 'engine = "mysql"', "`engine` changes from “postgres” to “mysql”"),
    ("aws_db_instance", "", "storage_encrypted = true", "`storage_encrypted` changes from nothing to “yes”"),
    ("aws_dynamodb_table", 'hash_key = "id"', 'hash_key = "id"\n  range_key = "at"', "`range_key` changes from nothing to “at”"),
    ("aws_s3_bucket", 'bucket = "${var.env}-orders"', 'bucket = "${var.env}-files"', "`bucket` changes from “…-orders” to “…-files”"),
    ("google_storage_bucket", 'location = "EU"', 'location = "US"', "`location` changes from “EU” to “US”"),
])  # fmt: skip
def test_a_setting_that_makes_it_anew(type_, before, after, why):
    [said] = losses(store(before, type_=type_), store(after, type_=type_))
    assert f" replaced: {why} at main.tf:" in said


@pytest.mark.parametrize(("type_", "before", "after"), [
    ("aws_db_instance", 'instance_class = "db.t3.micro"', 'instance_class = "db.t3.large"'),
    ("aws_db_instance", 'identifier = "one"', 'identifier = "two"'),
    ("aws_db_instance", "", "storage_encrypted = false"),
    ("aws_db_instance", "", 'kms_key_id = "abc"'),
    ("aws_s3_bucket", 'bucket = "orders"', "bucket = var.bucket"),
    ("aws_s3_bucket", 'bucket = "${var.env}-orders"', 'bucket = "${var.stage}-new-orders"'),
])  # fmt: skip
def test_a_setting_that_does_not_or_may_not(type_, before, after):
    assert losses(store(before, type_=type_), store(after, type_=type_)) == []


def test_another_name_in_the_files():
    moved = "moved {\n  from = aws_db_instance.orders\n  to   = aws_db_instance.main\n}\n"
    assert losses(store(), store(name="main")) == ["orders deleted: it is no longer in the files at main.tf:3"]
    assert losses(store(), store(name="main") + moved) == []
    let_go = "removed {\n  from = aws_db_instance.orders\n  lifecycle {\n    destroy = false\n  }\n}\n"
    assert losses(store(), let_go) == []
    assert losses(store(), let_go.replace("false", "true")) != []


def test_a_first_copy_is_the_one_that_was_there():
    assert losses(store(), store("count = 1")) == []


def test_a_store_that_goes_into_a_module():
    uses = 'module "data" {\n  source = "./data"\n}\n'
    after = {"main.tf": APP + uses, "data/main.tf": store()}
    assert len(losses(store(), after)) == 1
    after["main.tf"] += "moved {\n  from = aws_db_instance.orders\n  to = module.data.aws_db_instance.orders\n}\n"
    assert losses(store(), after) == []


def test_files_that_move_to_another_folder_lose_nothing():
    files = APP + store()
    assert losses({"infra/main.tf": files}, {"deploy/aws/main.tf": files}) == []
    assert len(losses({"infra/main.tf": files}, {})) == 1


def test_every_store_and_queue_has_its_settings():
    known = {type_ for cloud in ("aws", "google") for type_, sort in CLOUDS[cloud].types.items() if sort.sort in KEEPS}
    assert known == set(REPLACES)
