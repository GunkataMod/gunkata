// A very small stand-in for the browser's document, enough to run app.js under `node --test`.
// It keeps a tree of elements with attributes, classes, listeners and text; it does no layout.
'use strict';

class ClassList {
  constructor(node) { this.node = node; }
  names() { return String(this.node.className || '').split(/\s+/).filter(Boolean); }
  contains(name) { return this.names().includes(name); }
  add(name) { if (!this.contains(name)) this.node.className = this.names().concat(name).join(' '); }
  remove(name) { this.node.className = this.names().filter((item) => item !== name).join(' '); }
  toggle(name, on) {
    const want = on === undefined ? !this.contains(name) : !!on;
    if (want) this.add(name); else this.remove(name);
    return want;
  }
}

class Text {
  constructor(text) { this.nodeType = 3; this.data = String(text); this.parentNode = null; }
  get textContent() { return this.data; }
}

class Element {
  constructor(tag) {
    this.nodeType = 1;
    this.tagName = tag.toUpperCase();
    this.childNodes = [];
    this.attributes = {};
    this.listeners = {};
    this.className = '';
    this.classList = new ClassList(this);
    this.dataset = {};
    this.style = {};
    this.parentNode = null;
    this.value = '';
    this.checked = false;
    this.scrollTop = 0;
  }
  get id() { return this.attributes.id || ''; }
  get children() { return this.childNodes.filter((node) => node.nodeType === 1); }
  get disabled() { return 'disabled' in this.attributes; }
  setAttribute(name, value) {
    this.attributes[name] = String(value);
    if (name === 'value') this.value = String(value);
    if (name === 'checked') this.checked = true;
    if (name.startsWith('data-')) this.dataset[name.slice(5)] = String(value);
  }
  getAttribute(name) { return name in this.attributes ? this.attributes[name] : null; }
  removeAttribute(name) { delete this.attributes[name]; if (name.startsWith('data-')) delete this.dataset[name.slice(5)]; }
  addEventListener(type, listener) { (this.listeners[type] = this.listeners[type] || []).push(listener); }
  dispatch(type, event) { return Promise.all((this.listeners[type] || []).map((listener) => listener(event || { target: this }))); }
  // Focus as the browser does: the document remembers which element has it.
  focus() { if (this.ownerDocument) this.ownerDocument.activeElement = this; }
  // Press a button as a person would: a disabled one does nothing.
  click() { return this.disabled ? Promise.resolve([]) : this.dispatch('click'); }
  append(...nodes) {
    for (const node of nodes) {
      const child = node && node.nodeType ? node : new Text(node);
      child.parentNode = this;
      this.childNodes.push(child);
    }
  }
  replaceChildren(...nodes) { this.childNodes = []; this.append(...nodes); }
  get textContent() { return this.childNodes.map((node) => node.textContent).join(''); }
  set textContent(text) { this.childNodes = []; this.append(new Text(text)); }
  // Every element below this one, in document order.
  all() { return this.children.flatMap((child) => [child].concat(child.all())); }
  matches(selector) {
    if (selector.startsWith('#')) return this.id === selector.slice(1);
    if (selector.startsWith('.')) return this.classList.contains(selector.slice(1));
    return this.tagName === selector.toUpperCase();
  }
  querySelectorAll(selector) { return this.all().filter((node) => node.matches(selector)); }
  querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
}

function makeDocument() {
  const body = new Element('body');
  const document = {
    body,
    activeElement: null,
    createElement: (tag) => { const node = new Element(tag); node.ownerDocument = document; return node; },
    createTextNode: (text) => new Text(text),
    getElementById: (id) => body.all().find((node) => node.id === id) || null,
    querySelectorAll: (selector) => body.querySelectorAll(selector),
    querySelector: (selector) => body.querySelector(selector),
  };
  return document;
}

// The page as index.html lays it out: the tabs, one section per page, and the overlay for the song dialog.
function makePage(pages) {
  const document = makeDocument();
  const nav = document.createElement('nav');
  const main = document.createElement('main');
  for (const name of pages) {
    const tab = document.createElement('button');
    tab.className = 'tab';
    tab.setAttribute('data-page', name);
    tab.setAttribute('id', 'tab-' + name);
    nav.append(tab);
    const section = document.createElement('section');
    section.className = 'page';
    section.setAttribute('id', 'page-' + name);
    main.append(section);
  }
  const chip = document.createElement('div');
  chip.setAttribute('id', 'headset-chip');
  const overlay = document.createElement('div');
  overlay.className = 'overlay';
  overlay.setAttribute('id', 'overlay');
  const welcome = document.createElement('div');
  welcome.className = 'overlay';
  welcome.setAttribute('id', 'welcome');
  const banner = document.createElement('div');
  banner.className = 'banner hidden';
  banner.setAttribute('id', 'update-banner');
  const activity = document.createElement('div');
  activity.className = 'activity hidden';
  activity.setAttribute('id', 'activity');
  const back = document.createElement('div');
  back.className = 'row back-bar hidden';
  back.setAttribute('id', 'page-back');
  main.childNodes.unshift(back);
  back.parentNode = main;
  document.body.append(nav, banner, activity, main, chip, overlay, welcome);
  return document;
}

module.exports = { Element, makeDocument, makePage };
