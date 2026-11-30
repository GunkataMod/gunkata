// The window on a small screen. Nothing here draws a page: the stand-in document has no layout. What can be
// checked is what the layout is made of: the sizes the window may take (tauri.conf.json) and every fixed width
// in the style sheet, which must leave the page usable in a 1024 x 720 window and in the smallest one allowed.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');

const css = fs.readFileSync(path.join(__dirname, 'style.css'), 'utf8');
const windowConfig = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'src-tauri', 'tauri.conf.json'), 'utf8')).app.windows[0];

// The declarations of the first rule for `selector`, outside any @media block.
function rule(selector) {
  const found = new RegExp('(^|\\n)' + selector.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ' \\{([^}]*)\\}').exec(css);
  assert.ok(found, 'a rule for ' + selector);
  return found[2];
}

// The widest the list of pages is at a window width, and the page's side padding there.
function chrome(width) {
  const narrow = /@media \(max-width: (\d+)px\) \{ body \{ grid-template-columns: (\d+)px minmax\(0, 1fr\); \} main \{ padding-left: (\d+)px; padding-right: (\d+)px; \} \}/.exec(css);
  assert.ok(narrow, 'the rule for a narrow window');
  if (width <= Number(narrow[1])) return { nav: Number(narrow[2]), padding: Number(narrow[3]) + Number(narrow[4]) };
  return { nav: Number(/grid-template-columns: (\d+)px/.exec(rule('body'))[1]), padding: 64 };
}

test('the window may be made small enough for a 1024 x 720 screen', () => {
  // The frame (title bar, borders) and a taskbar take some of the screen: leave room for them.
  assert.ok(windowConfig.minWidth <= 1000 && windowConfig.minHeight <= 640, JSON.stringify(windowConfig));
  assert.ok(windowConfig.width >= windowConfig.minWidth && windowConfig.height >= windowConfig.minHeight);
});

test('the page takes the room the window has, and the list of pages scrolls instead of pushing it out', () => {
  assert.match(rule('body'), /grid-template-columns: \d+px minmax\(0, 1fr\)/, 'a wide table or a long path cannot widen the page');
  assert.match(rule('body'), /grid-template-rows: minmax\(0, 1fr\)/);
  assert.match(rule('main'), /overflow-y: auto/);
  assert.match(rule('main'), /min-width: 0/);
  assert.match(rule('nav'), /overflow-y: auto/);
  assert.match(rule('.mono'), /word-break: break-all/, 'a path (the adb in use) wraps');
});

test('no fixed width is wider than the page in the smallest window', () => {
  for (const width of [windowConfig.minWidth, 1008]) {             // 1008: what is left of 1024 inside a window frame
    const { nav, padding } = chrome(width);
    const room = width - nav - padding;
    assert.ok(room >= 600, `the page is ${room} wide in a ${width} window`);
    // Every width given in pixels that an element cannot go below: width, min-width, a grid column, minmax(Npx, ...).
    const fixed = [];
    for (const found of css.matchAll(/(?:^|[\s;{])(?:min-)?width: (\d+)px/g)) fixed.push(Number(found[1]));
    for (const found of css.matchAll(/minmax\((\d+)px/g)) fixed.push(Number(found[1]));
    for (const found of css.matchAll(/grid-template-columns: (\d+)px 1fr/g)) fixed.push(Number(found[1]) + 20 + 200);   // a fixed column, the gap, and something beside it
    assert.ok(fixed.length >= 4, 'the widths were found');
    for (const size of fixed) assert.ok(size <= room, `${size}px fits the ${room}px page of a ${width} window`);
  }
});

test('two columns become one before they are too narrow to read', () => {
  // The dialog's halves and the level page's cover column fold at 760: below the smallest window they never show side by side cramped.
  assert.match(css, /@media \(max-width: 760px\) \{ \.halves \{ grid-template-columns: 1fr; \} \}/);
  assert.match(css, /@media \(max-width: 760px\) \{ \.detail \{ grid-template-columns: 1fr; \} \}/);
  assert.match(rule('.dialog'), /width: min\(820px, 100%\)/);
  assert.match(rule('.dialog'), /max-height: 100%; overflow-y: auto/);
});
