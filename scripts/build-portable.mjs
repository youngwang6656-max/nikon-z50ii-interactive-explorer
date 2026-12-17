/** Bundle Vite output, both quality tiers and just the resources the GLBs use.
 * The browser reads its own bytes via blob URLs, with no network or server. */
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { dirname, extname, resolve, sep, posix } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const dist = resolve(root, 'dist');
const output = resolve(root, 'release/Z50II-Offline.html');
const read = (name) => {
  const path = resolve(dist, name);
  assert(path.startsWith(dist + sep), name);
  return readFile(path);
};
const mime = {
  '.glb': 'model/gltf-binary', '.png': 'image/png', '.jpg': 'image/jpeg',
  '.webp': 'image/webp', '.hdr': 'image/vnd.radiance', '.json': 'application/json',
  '.wasm': 'application/wasm', '.js': 'text/javascript',
};
const files = Object.create(null);
async function embed(asset) {
  const name = posix.normalize(asset);
  if (files[name]) return;
  const type = mime[extname(name)];
  assert(type, name);
  const data = await read(name);
  files[name] = [type, data.toString('base64')];
  if (!name.endsWith('.glb')) return;
  const doc = JSON.parse(data.subarray(20, 20 + data.readUInt32LE(12)));
  for (const image of doc.images ?? []) {
    if (image.uri) await embed(posix.join(posix.dirname(name), image.uri));
  }
}

const manifest = JSON.parse(await read('assembly-manifest.json'));
assert.equal(manifest.parts.length, 100);
assert.equal(manifest.modules.length, 8);
for (const name of [
  'assembly-manifest.json', 'assets/environment/studio-neutral-1k.hdr',
  'assets/draco/draco_decoder.js', 'assets/draco/draco_decoder.wasm',
  'assets/draco/draco_wasm_wrapper.js',
]) await embed(name);
for (const group of manifest.modules) {
  for (const tier of ['high', 'low']) await embed(group.urls[tier]);
}
let html = (await read('index.html')).toString();
const script = html.match(/<script type="module"[^>]*src="([^"]+)"[^>]*><\/script>/);
const style = html.match(/<link rel="stylesheet"[^>]*href="([^"]+)"[^>]*>/);
assert(script && style, 'Missing Vite script or stylesheet');
const code = (await read(script[1])).toString();
const css = (await read(style[1])).toString();
assert(!/url\((?!['"]?data:)/.test(css), 'External stylesheet references need bundling');
const notices = (await readFile(resolve(root, 'public/third-party-notices.txt'), 'utf8'))
  .replace(/\r\n/g, '\n').trimEnd() + '\n\n';
const escape = (input) => input.replace(/<\/script/gi, '<\\/script');
function installOfflineAssets(assets) {
  const base = new URL('.', document.baseURI).href;
  const cache = new Map();
  window.z50iiOffline = (url) => {
    if (/^(data|blob):/.test(url)) return url;
    const canonical = new URL(url, base).href;
    if (!canonical.startsWith(base)) throw new Error('Unexpected asset location');
    const name = canonical.slice(base.length);
    if (cache.has(name)) return cache.get(name);
    const record = assets[name];
    if (!record) throw new Error('Missing embedded resource ' + name);
    const [type, encoded] = record;
    const chunks = [];
    for (let i = 0; i < encoded.length; i += 65536) {
      const raw = atob(encoded.slice(i, i + 65536));
      const chunk = new Uint8Array(raw.length);
      for (let j = 0; j < raw.length; j++) chunk[j] = raw.charCodeAt(j);
      chunks.push(chunk);
    }
    const objectUrl = URL.createObjectURL(new Blob(chunks, { type }));
    cache.set(name, objectUrl);
    delete assets[name];
    return objectUrl;
  };
  window.addEventListener('pagehide', (event) => {
    if (!event.persisted) cache.forEach((url) => URL.revokeObjectURL(url));
  });
}
html = html.replace(script[0], '').replace(style[0], () => '<style>' + css + '</style>')
  .replace('</body>', () => [
    '<script type="text/plain" id="licenses">', escape(notices), '</script>',
    '<script>', '(' + installOfflineAssets.toString() + ')(' + JSON.stringify(files) + ');', '</script>',
    '<script type="module">', escape(code), '</script>', '</body>',
  ].join('\n'));
await mkdir(dirname(output), { recursive: true });
await writeFile(output, html);
console.log('Portable viewer', output, Object.keys(files).length, 'assets,', Buffer.byteLength(html), 'bytes');
