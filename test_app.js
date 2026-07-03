/**
 * Tests automatises pour les fonctions pures de app.js (Gestionnaire de Projets).
 *
 * Lancer avec : node test_app.js
 *
 * Aucune dependance externe (pas de npm install) : on utilise le module
 * natif "vm" pour charger app.js dans un contexte avec des objets
 * navigateur minimaux (document/window/localStorage factices), afin de
 * pouvoir appeler les fonctions utilitaires pures sans navigateur reel.
 */
const fs = require('fs');
const vm = require('vm');
const assert = require('assert');
const path = require('path');

function makeStubElement() {
    return {
        style: {},
        classList: { add() {}, remove() {}, toggle() {}, contains() { return false; } },
        addEventListener() {},
        appendChild() {},
        removeChild() {},
        remove() {},
        querySelector() { return null; },
        querySelectorAll() { return []; },
        setAttribute() {},
        getAttribute() { return null; },
    };
}

const sandbox = {
    document: {
        getElementById() { return makeStubElement(); },
        querySelector() { return null; },
        querySelectorAll() { return []; },
        addEventListener() {},
        createElement() { return makeStubElement(); },
        body: makeStubElement(),
        documentElement: makeStubElement(),
    },
    localStorage: {
        _store: {},
        getItem(k) { return Object.prototype.hasOwnProperty.call(this._store, k) ? this._store[k] : null; },
        setItem(k, v) { this._store[k] = String(v); },
        removeItem(k) { delete this._store[k]; },
    },
    location: { href: 'http://localhost:8742/', search: '' },
    navigator: { serviceWorker: undefined },
    fetch() { return Promise.resolve({ ok: true, json: () => Promise.resolve({}) }); },
    setTimeout, setInterval, clearTimeout, clearInterval,
    console,
    Math, Date, JSON, RegExp, Array, Object, String, Number,
};
sandbox.window = sandbox;

vm.createContext(sandbox);
const code = fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8');
vm.runInContext(code, sandbox, { filename: 'app.js' });

let passed = 0;
let failed = 0;

function test(name, fn) {
    try {
        fn();
        passed++;
        console.log('  ok - ' + name);
    } catch (e) {
        failed++;
        console.log('  FAIL - ' + name + ' : ' + e.message);
    }
}

console.log('escHtml()');
test('echappe & < > "', () => {
    assert.strictEqual(sandbox.escHtml('<b>&"test"</b>'), '&lt;b&gt;&amp;&quot;test&quot;&lt;/b&gt;');
});
test('script XSS complet correctement echappe', () => {
    assert.strictEqual(
        sandbox.escHtml('<script>alert(1)</script>'),
        '&lt;script&gt;alert(1)&lt;/script&gt;'
    );
});
test('chaine vide ou null ne plante pas', () => {
    assert.strictEqual(sandbox.escHtml(''), '');
    assert.strictEqual(sandbox.escHtml(null), '');
    assert.strictEqual(sandbox.escHtml(undefined), '');
});
test('texte normal inchange', () => {
    assert.strictEqual(sandbox.escHtml('Bonjour le monde'), 'Bonjour le monde');
});

console.log('escJsStr()');
test('echappe apostrophe (protection XSS onclick)', () => {
    assert.strictEqual(sandbox.escJsStr("plan d'assemblage"), "plan d\\'assemblage");
});
test('echappe backslash avant apostrophe (ordre correct)', () => {
    assert.strictEqual(sandbox.escJsStr('a\\b'), 'a\\\\b');
});
test('neutralise un payload injection classique', () => {
    const payload = "x'); alert(1); //";
    const safe = sandbox.escJsStr(payload);
    // Le payload combine a escHtml() ne doit plus permettre de sortir
    // de la chaine JS a guillemets simples : l'apostrophe doit etre echappee
    assert.ok(safe.indexOf("\\'") !== -1);
});
test('escHtml + escJsStr combines restituent la chaine originale au decodage', () => {
    const original = "x'); alert(1); //.stl";
    const combined = sandbox.escHtml(sandbox.escJsStr(original));
    // Reconstitue ce que ferait le navigateur : decode l'entite HTML puis
    // interprete la chaine JS a guillemets simples
    const htmlDecoded = combined.replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"');
    const jsDecoded = new Function("return '" + htmlDecoded.replace(/\\\\/g, '\\\\\\\\') + "'")();
    assert.strictEqual(jsDecoded, original);
});

console.log('genId()');
test('genere un identifiant non vide', () => {
    const id = sandbox.genId();
    assert.ok(typeof id === 'string' && id.length > 0);
});
test('genere des identifiants differents a chaque appel', () => {
    const ids = new Set();
    for (let i = 0; i < 50; i++) ids.add(sandbox.genId());
    assert.strictEqual(ids.size, 50);
});

console.log('fmtTime()');
test('moins d\'une heure -> minutes', () => {
    assert.strictEqual(sandbox.fmtTime(1800), '30min');
});
test('plus d\'une heure -> format XhYY', () => {
    assert.strictEqual(sandbox.fmtTime(5400), '1h30');
});
test('zero seconde', () => {
    assert.strictEqual(sandbox.fmtTime(0), '0min');
});

console.log('statusLabel() / statusCls()');
test('libelles francais corrects', () => {
    assert.strictEqual(sandbox.statusLabel('todo'), 'À faire');
    assert.strictEqual(sandbox.statusLabel('prog'), 'En cours');
    assert.strictEqual(sandbox.statusLabel('done'), 'Terminé');
    assert.strictEqual(sandbox.statusLabel('block'), 'Bloqué');
});
test('statut inconnu renvoie tel quel', () => {
    assert.strictEqual(sandbox.statusLabel('xyz'), 'xyz');
});
test('classes CSS correctes', () => {
    assert.strictEqual(sandbox.statusCls('todo'), 's-todo');
    assert.strictEqual(sandbox.statusCls('done'), 's-done');
});

console.log('hlText()');
test('sans recherche, echappe simplement', () => {
    assert.strictEqual(sandbox.hlText('<b>test</b>', ''), '&lt;b&gt;test&lt;/b&gt;');
});
test('surligne le terme trouve sans casser l\'echappement', () => {
    const result = sandbox.hlText('Bonjour <b>monde</b>', 'monde');
    assert.ok(result.indexOf('&lt;b&gt;') !== -1);
    assert.ok(result.indexOf('<mark') !== -1);
});
test('caracteres speciaux regex dans la recherche ne plantent pas', () => {
    assert.doesNotThrow(() => sandbox.hlText('prix: 10€ (promo)', '('));
});

console.log('');
console.log(passed + ' tests reussis, ' + failed + ' echoues');
process.exit(failed > 0 ? 1 : 0);
