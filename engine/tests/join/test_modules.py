"""Which file an import leads to."""

import pytest

from whorl_core.join.modules import MISSING, Modules
from whorl_core.join.settings import Settings

FILES = ["app/a.ts", "app/src/b.ts", "ui/src/index.ts", "ui/src/button.tsx", "ui/form.ts", "base/x.ts"]


@pytest.mark.parametrize(
    ("spec", "settings", "file"),
    [
        ("./src/b", {}, "app/src/b.ts"),
        ("../ui/src", {}, "ui/src/index.ts"),
        ("@/b", {"app/tsconfig.json": '{"compilerOptions": {"paths": {"@/*": ["./src/*"]}}}'}, "app/src/b.ts"),
        ("@/b", {"tsconfig.json": '{"compilerOptions": {"baseUrl": "app", "paths": {"@/*": ["src/*"]}}}'}, "app/src/b.ts"),
        ("@/gone", {"app/tsconfig.json": '{"compilerOptions": {"paths": {"@/*": ["./src/*"]}}}'}, MISSING),
        ("src/b", {"app/tsconfig.json": '{"compilerOptions": {"baseUrl": "."}}'}, "app/src/b.ts"),
        ("react", {"app/tsconfig.json": '{"compilerOptions": {"baseUrl": "."}}'}, None),
        ("x", {"app/tsconfig.json": '{"extends": "../base/ts"}', "base/ts.json": '{"compilerOptions": {"baseUrl": "."}}'}, None),
        (
            "~x",
            {"app/tsconfig.json": '{"extends": "../tsconfig.base.json"}', "tsconfig.base.json": '{"compilerOptions": {"paths": {"~*": ["base/*"]}}}'},
            "base/x.ts",
        ),
        (
            "@/b",
            {"app/tsconfig.json": '{"files": []}', "app/tsconfig.app.json": '{"compilerOptions": {"paths": {"@/*": ["src/*"]}}}'},
            "app/src/b.ts",
        ),
        ("@/b", {"app/tsconfig.json": '{ // why\n "compilerOptions": {"paths": {"@/*": ["./src/*",],},}, /* x */ }'}, "app/src/b.ts"),
        ("@acme/ui", {"ui/package.json": '{"name": "@acme/ui", "main": "./dist/index.js"}'}, "ui/src/index.ts"),
        ("@acme/ui/button", {"ui/package.json": '{"name": "@acme/ui", "exports": {"./*": {"import": "./dist/*.js"}}}'}, "ui/src/button.tsx"),
        ("@acme/ui/form", {"ui/package.json": '{"name": "@acme/ui"}'}, "ui/form.ts"),
        ("@acme/ui/gone", {"ui/package.json": '{"name": "@acme/ui"}'}, MISSING),
        ("node:fs", {"app/tsconfig.json": "not json"}, None),
    ],
)
def test_an_import_leads_to_a_file(spec, settings, file):
    if spec == "x":
        file = "base/x.ts"  # a base folder set in the file it extends
    assert Modules(FILES, Settings(settings)).resolve("app/a.ts", spec, set()) == file


def test_it_remembers_where_it_looked_in_vain():
    looked = set()
    assert Modules(FILES, Settings({})).resolve("app/a.ts", "./new", looked) == MISSING
    assert {"app/new.ts", "app/new/index.tsx"} <= looked


def test_a_new_version_number_means_the_same():
    old, new, other = (Settings({"package.json": text}).digest() for text in ('{"name": "a", "version": "1"}', '{"name": "a", "version": "2"}', '{"name": "b"}'))
    assert old == new != other
