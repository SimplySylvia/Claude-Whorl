/** Run the scripts that sit beside the page. A page opened from disk may read nothing else. */

/**
 * Run a script. A promise of whether it was there.
 *
 * Parameters
 * ----------
 * file : string
 *     Its path from the page.
 *
 * Returns
 * -------
 * Promise<boolean>
 *     Whether it ran.
 */
export function runScript(file) {
  return new Promise(done => {
    const script = document.createElement('script');
    // Without a new address each time, the browser would answer with the script it already has.
    script.src = `${file}?${Date.now()}`;
    script.onload = script.onerror = e => {
      script.remove();
      done(e.type === 'load');
    };
    document.head.append(script);
  });
}
