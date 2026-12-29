/* Dump one issue of the Scorigami Report as JSON, for the one-pager builder.
   Usage: node tools/dump_issue.js <path-to-index.html> <week>
   The issue objects are JS literals in the page, so they are evaluated
   rather than parsed by hand. */
const fs = require('fs');

const [, , src, weekArg] = process.argv;
const week = Number(weekArg);
const html = fs.readFileSync(src, 'utf8');

function block(decl) {
  const i = html.indexOf(decl);
  if (i < 0) throw new Error('not found: ' + decl);
  let k = html.indexOf('{', i), depth = 0;
  for (;; k++) {
    if (html[k] === '{') depth++;
    else if (html[k] === '}') depth--;
    if (depth === 0) break;
  }
  return html.slice(html.indexOf('{', i), k + 1);
}

const ISSUE = eval('(' + block('const ISSUE={') + ')');
const PAST = eval('(' + block('const ISSUE_PAST=') + ')');

const issue = ISSUE.wk === week ? ISSUE : PAST[week];
if (!issue) throw new Error('no issue for week ' + week);

/* NEWS is an array literal, so the brace matcher above does not suit it */
const na = html.slice(html.indexOf('const NEWS=['));
const newsArr = eval('(' + na.slice(na.indexOf('['), na.indexOf('];') + 1) + ')');
const hl = (newsArr.find(n => n.w === week) || {}).hl || '';

process.stdout.write(JSON.stringify({ issue, hl }, null, 1));
