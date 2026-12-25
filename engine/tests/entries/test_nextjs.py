"""The routes of Next.js, from the files and what they export."""

import pytest

from whorl_core.entries.exports import next_path


@pytest.mark.parametrize(
    ("file", "path"),
    [
        ("app/route.ts", "/"),
        ("src/app/api/users/[id]/route.ts", "/api/users/[id]"),
        ("app/(shop)/api/@side/orders/route.tsx", "/api/orders"),
        ("apps/web/app/api/app/route.ts", "/api/app"),
        ("pages/api/index.ts", "/api"),
        ("src/pages/api/orders/[...rest].ts", "/api/orders/[...rest]"),
        ("app/_lib/route.ts", None),
        ("lib/app/api/route.ts", None),
        ("app/api/users/page.tsx", None),
    ],
)
def test_a_file_stands_for_a_web_path(file, path):
    assert next_path(file, {"", "apps/web"})[0] == path


@pytest.mark.parametrize(
    ("code", "entry"),
    [
        ("export async function GET() {}", "GET /x runs GET"),
        ("export const GET = async () => {}", "GET /x runs GET"),
        ("export const GET = withAuth(async () => {})", "GET /x runs GET"),
        ("export const GET = wrap({ schema, handler: async () => {} })", "GET /x runs <handler>"),
        ("const handler = wrap({ run: () => {} })\nexport { handler as GET }", "GET /x runs <run>"),
        ("export const { GET } = serve({ tasks: [() => {}] })", "GET /x runs <function>"),
        ("import { show } from './show'\nexport const GET = show", "GET /x runs show"),
        ("export { show as GET } from './show'", "GET /x runs show"),
        ("export * from './other'", "GET /x runs GET"),
        ("import { handlers } from 'next-auth'\nexport const GET = handlers", "GET /x runs "),
    ],
)
def test_each_way_to_export_a_handler(listed, code, entry):
    files = {"app/x/route.ts": code, "app/x/show.ts": "export function show() {}", "app/x/other.ts": "export function GET() {}"}
    assert listed(files) == [entry]


@pytest.mark.parametrize(
    ("code", "found"),
    [
        ("export default async function handler(req, res) {}", ["ANY /api/x runs handler"]),
        ("export default async (req, res) => {}", ["ANY /api/x runs default"]),
        ("const handler = async () => {}\nexport default handler", ["ANY /api/x runs handler"]),
        ("export default withAuth(async () => {})", ["ANY /api/x runs <withAuth>"]),
        (
            "export default routes({ GET: route({ fn: async () => {} }), POST: async () => {} })",
            ["GET /api/x runs <fn>", "POST /api/x runs <POST>"],
        ),
    ],
)
def test_the_pages_folder_has_one_handler_for_all(listed, code, found):
    assert listed({"pages/api/x.ts": code}) == found


def test_other_exports_are_no_routes(listed):
    assert listed({"app/x/route.ts": "export const dynamic = 'force-dynamic'", "lib/x.ts": "export function GET() {}"}) == []
