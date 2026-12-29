import { execSync } from 'node:child_process';
import { copyFileSync, existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const widget = fileURLToPath(new URL('../../customer-widget/', import.meta.url));
if (!existsSync(new URL('../../customer-widget/node_modules/', import.meta.url))) {
  execSync('npm ci', { cwd: widget, stdio: 'inherit' });
}
execSync('npm run build', { cwd: widget, stdio: 'inherit' });
copyFileSync(
  new URL('../../customer-widget/dist/returnless-widget.js', import.meta.url),
  new URL('../public/returnless-widget.js', import.meta.url)
);
