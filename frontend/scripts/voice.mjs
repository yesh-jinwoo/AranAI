// Install reviewed browser artifacts outside Git. No audio or user data is accessed.
import { createHash } from 'node:crypto';
import { createReadStream } from 'node:fs';
import { mkdir, mkdtemp, readFile, rename, rm } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { execFileSync } from 'node:child_process';

const root = fileURLToPath(new URL('../public/voice-assets/', import.meta.url));
const manifest = JSON.parse(await readFile(new URL('voice-assets.json', import.meta.url)));
const variant = process.argv.includes('--tiny') ? 'tiny' : 'small';
const { base, files } = manifest.models[variant];
const assets = Object.entries(manifest.runtime);
for (const [file, sha256] of Object.entries(files)) {
  assets.push(['whisper/' + file, { url: base + file, sha256 }]);
}

async function matches(path, expected) {
  const hash = createHash('sha256');
  try {
    for await (const chunk of createReadStream(path)) hash.update(chunk);
    return hash.digest('hex') === expected;
  } catch (err) {
    if (err.code === 'ENOENT') return false;
    throw err;
  }
}

const pending = [];
for (const [file, { url, sha256 }] of assets) {
  if (!await matches(join(root, file), sha256)) pending.push({ file, url, sha256 });
}
if (pending.length && process.argv.includes('--check')) {
  console.error('Missing or mismatched assets:', pending.map(item => item.file).join(', '));
  process.exit(1);
}
if (pending.length) {
  // Stage outside the public tree. Never activate a partially downloaded model.
  const stage = await mkdtemp(fileURLToPath(new URL('../.voice-install-', import.meta.url)));
  try {
    for (const { file, url, sha256 } of pending) {
      const temp = join(stage, file);
      await mkdir(dirname(temp), { recursive: true });
      console.log('Downloading', file);
      execFileSync('curl', ['--disable', '--fail', '--location', '--proto', '=https',
        '--proto-redir', '=https', '--retry', '4', '--retry-all-errors', '--connect-timeout',
        '30', '--max-time', '900', '--output', temp, url], { stdio: 'inherit' });
      if (!await matches(temp, sha256)) throw new Error('Checksum mismatch for ' + file);
    }
    for (const { file } of pending) {
      await mkdir(dirname(join(root, file)), { recursive: true });
      await rename(join(stage, file), join(root, file));
    }
  } finally {
    await rm(stage, { recursive: true, force: true });
  }
}
console.log('Verified', assets.length, 'files for local Whisper', variant);
