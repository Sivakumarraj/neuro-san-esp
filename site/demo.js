'use strict';
const get = id => document.getElementById(id);
const pairs = [];
for (const suite of record.suites) {
  const tasks = new Map();
  for (const row of suite.results) {
    if (!tasks.has(row.task_id)) tasks.set(row.task_id, {});
    tasks.get(row.task_id)[row.network] = row;
  }
  for (const pair of tasks.values()) {
    if (pair.designer && pair['2cc4']) pairs.push([pair.designer, pair['2cc4']]);
  }
}
const jump = get('jump'), seek = get('seek'), play = get('play');
let index = 0, timer;
pairs.forEach(([row], i) => jump.add(new Option(
  row.task_id + ' · ' + (row.suite === 'fitness' ? 'Fitness' : 'FRESH'), i)));
seek.max = pairs.length;
function add(parent, tag, value, style = '') {
  const el = document.createElement(tag);
  el.textContent = value;
  el.className = style;
  parent.append(el);
  return el;
}
function show(i) {
  index = (i + pairs.length) % pairs.length;
  jump.value = index;
  seek.value = index + 1;
  const pair = pairs[index];
  get('q').textContent = pair[0].question;
  get('expected').textContent = pair[0].expected;
  get('count').textContent = (index + 1) + ' / ' + pairs.length;
  get('answers').replaceChildren();
  for (const row of pair) {
    const article = add(get('answers'), 'article', '');
    const head = add(article, 'div', '', 'row');
    add(head, 'h3', row.network === 'designer' ? 'Designer' : 'ESP 2cc4');
    add(head, 'span', row.correct ? 'Correct' : 'Incorrect', row.correct ? 'badge' : 'badge miss');
    add(article, 'div', row.tokens.toLocaleString('en-US') + ' tokens · ' +
      row.model_calls + ' calls · ' + row.seconds.toFixed(2) + ' s', 'metrics');
    const answer = add(article, 'p', row.answer);
    if (answer.scrollHeight > answer.clientHeight) answer.tabIndex = 0;
  }
}
function stop() {
  clearInterval(timer);
  timer = null;
  play.textContent = '▶  Play';
}
function move(i) { stop(); show(i); }
get('prev').onclick = () => move(index - 1);
get('next').onclick = () => move(index + 1);
jump.onchange = () => move(Number(jump.value));
seek.oninput = () => move(Number(seek.value) - 1);
play.onclick = () => {
  if (timer) return stop();
  if (index === pairs.length - 1) show(0);
  play.textContent = 'Ⅱ  Pause';
  timer = setInterval(() => {
    show(index + 1);
    if (index === pairs.length - 1) stop();
  }, 8000);
};
document.addEventListener('visibilitychange', () => { if(document.hidden) stop(); });
show(0);
