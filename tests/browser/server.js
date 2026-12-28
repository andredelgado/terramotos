// A small static file server for the browser tests. Python's http.server accepts only five
// queued connections, which is too few once two test pages each fetch the page's modules.
const http = require('http'), fs = require('fs'), path = require('path');
const root = fs.realpathSync(process.argv[2] || 'site'), port = Number(process.argv[3] || 8765);
const types = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8',
  '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png', '.xml': 'application/xml' };
http.createServer(async (request, response) => {
  let pathname;
  try {
    pathname = decodeURIComponent(new URL(request.url, 'http://x').pathname);
  } catch {
    response.writeHead(400).end(); return;
  }
  if (pathname.includes('\0')) { response.writeHead(400).end(); return; }
  let file = path.join(root, pathname);
  if (file.endsWith(path.sep) || file === root) file = path.join(file, 'index.html');
  try {
    file = await fs.promises.realpath(file);
    const relative = path.relative(root, file);
    if (relative === '..' || relative.startsWith('..' + path.sep) || path.isAbsolute(relative)) {
      response.writeHead(403).end(); return;
    }
    const data = await fs.promises.readFile(file);
    response.writeHead(200, { 'Content-Type': types[path.extname(file)] || 'application/octet-stream', 'Cache-Control': 'no-store' }).end(data);
  } catch {
    response.writeHead(404).end('Not found');
  }
}).listen(port, '127.0.0.1');
