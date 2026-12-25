"""The routes of NestJS."""

import pytest

START = "import { Controller, Get } from '@nestjs/common'\n"


@pytest.mark.parametrize(
    ("code", "found"),
    [
        ("@Controller('a') export class A { @Get() all() {} }", ["GET /a runs A.all"]),
        ("@Controller() class A { @Post('b') @Use(X) add = async () => {} }", ["POST /b runs A.add"]),
        ("@Controller(['a', 'b']) class A { @All(':id') one() {} }", ["ANY /a/:id runs A.one", "ANY /b/:id runs A.one"]),
        ("@Controller({ path: PATHS.a }) class A {\n@Get('x')\n// why\n@Use(X)\none() {} }", ["GET /${PATHS.a}/x runs A.one"]),
        ("@Controller('a') class A { @Get() @Post('b') both() {} other() {} }", ["GET /a runs A.both", "POST /a/b runs A.both"]),
        ("class A { @Get() all() {} }\n@Injectable() class B { @Get() all() {} }", []),
    ],
)
def test_a_controller(listed, code, found):
    assert listed({"a.ts": START + code}) == found


def test_another_library_with_the_same_words_is_not_read(listed):
    assert listed({"a.ts": "import { Controller, Get } from 'other'\n@Controller('a') class A { @Get() all() {} }"}) == []


@pytest.mark.parametrize(
    ("setting", "found"),
    [
        ("app.setGlobalPrefix('api')", ["/api/a", "/api/health/db"]),
        ("app.setGlobalPrefix('api', { exclude: ['health{/*rest}', ...MORE] })", ["/api/a", "/health/db"]),
        ("app.setGlobalPrefix('api', { exclude: ['health', { path: 'a', method: 1 }] })", ["/a", "/api/health/db"]),
        ("app.setGlobalPrefix('api', { exclude: [':any/db'] })", ["/api/a", "/health/db"]),
        ("app.enableVersioning()", ["/health/db", "/v2/a"]),
        ("app.enableVersioning({ type: VersioningType.HEADER, header: 'v' })", ["/a", "/health/db"]),
        ("app.enableVersioning({ prefix: false, defaultVersion: ['1', VERSION_NEUTRAL] })", ["/1/health/db", "/2/a", "/health/db"]),
        ("app.setGlobalPrefix(BASE); app.enableVersioning({ type: VersioningType.URI })", ["/${BASE}/health/db", "/${BASE}/v2/a"]),
    ],
)
def test_what_the_app_sets_changes_the_path(listed, setting, found):
    files = {
        "api/src/main.ts": f"async function start(app) {{ {setting} }}",
        "api/src/users/a.ts": START + "@Controller({ path: 'a', version: '2' }) class A { @Get() all() {} }",
        "api/src/health.ts": START + "@Controller('health') class H { @Get('db') db() {} }",
        "other/src/b.ts": START + "@Controller('b') class B { @Get() @Version('3') all() {} }",
    }
    assert [line.split()[1] for line in listed(files)] == sorted([*found, "/b"])
