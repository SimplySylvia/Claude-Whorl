/** The dialog about where production data comes from. */

import { esc } from '../core/dom.js';
import { dialog } from '../core/messages.js';
import { INTEG, SAMPLE } from '../data/index.js';
import { closeMenus } from '../shell/menus.js';

/** What is read from Datadog, for the sample. */
const FROM_DATADOG = `<h3 style="margin:14px 0 6px">What /whorl:ingest reads from Datadog</h3><table><tbody>
 <tr><td><code>search_datadog_spans</code>, <code>aggregate_spans</code></td><td>Call rates, p95 and errors per box and arrow; arrows seen only in traces (risk-svc)</td></tr>
 <tr><td><code>get_datadog_trace</code></td><td>Slow traces for the waterfall and play-through</td></tr>
 <tr><td><code>analyze_datadog_logs</code></td><td>Log patterns per box, and state changes seen in logs (FULFILLED → PAID)</td></tr>
 <tr><td><code>get_datadog_database_query_performance</code>, <code>…_explain_plans</code>, <code>…_schemas</code></td><td>The data map: query signatures, plans, indexes</td></tr>
 <tr><td><code>search_datadog_entities</code></td><td>Services and owners, to name boxes and spot services with no code here</td></tr></tbody></table>`;

/** What is read from a file of traces and from a database, for every other map. */
const FROM_OTHERS = `<h3 style="margin:14px 0 6px">What /whorl:ingest reads from OpenTelemetry traces</h3><table><tbody>
 <tr><td>Requests and jobs</td><td>How often each route and worker ran, how long it took and how often it failed</td></tr>
 <tr><td>Queries, and calls to other services</td><td>The same for the line of code that sent them</td></tr>
 <tr><td>Functions with a span of their own</td><td>The same for the function</td></tr></tbody></table>
 <h3 style="margin:14px 0 6px">What it asks a PostgreSQL server, without changing anything</h3><table><tbody>
 <tr><td>Tables and indexes</td><td>Columns, about how many rows, and how often each index was used</td></tr>
 <tr><td>Queries</td><td>Their words without the values, how often each ran and how long it took, and how the server would do it</td></tr></tbody></table>`;

/** Open the list of sources, and what each is asked for. */
export function showIntegrations() {
  closeMenus();
  dialog(
    'Integrations',
    `<p class="note">Runtime data turns guesses into measurements: real call rates on every arrow, latency on every box, and findings marked "seen in production". whorl stores aggregates and parameterized query text only, never raw log lines or request data.</p>
${INTEG.length ? `<table class="integ"><tbody>${INTEG.map(i => `<tr><td><b>${esc(i.name)}</b><br><span class="note">${esc(i.what)}</span></td><td><span class="pill ${i.state === 'connected' ? 'new' : 'base'}">${i.state}</span>${i.last ? `<br><span class="note">${esc(i.last)}</span>` : ''}</td><td class="note">${esc(i.via)}${i.scope ? `<br>${esc(i.scope)}` : ''}${i.counts ? `<br>${esc(i.counts)}` : ''}</td></tr>`).join('')}</tbody></table>` : '<p>No source is connected to this map.</p>'}
 ${SAMPLE ? FROM_DATADOG : FROM_OTHERS}
`,
  );
}
