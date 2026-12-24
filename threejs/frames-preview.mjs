// Fotogramas sueltos en tiempos dados (inspección visual).
// Uso: node frames-preview.mjs story.json outdir t1 t2 ...
import puppeteer from 'puppeteer';
import { readFileSync, mkdirSync, writeFileSync, existsSync, statSync } from 'node:fs';
import { createServer } from 'node:http';
import { dirname, resolve, join } from 'node:path';
import { fileURLToPath } from 'node:url';
const here = dirname(fileURLToPath(import.meta.url));
const [storyPath, outDir, ...times] = process.argv.slice(2);
const story = JSON.parse(readFileSync(resolve(process.cwd(), storyPath), 'utf8'));
const types = { '.html':'text/html', '.js':'text/javascript', '.json':'application/json' };
const server = createServer((req,res)=>{
  let path = decodeURIComponent(new URL(req.url,'http://x').pathname);
  if (path==='/') path='/index.html';
  const file = resolve(here,'.'+path);
  if (!file.startsWith(here)||!existsSync(file)||!statSync(file).isFile()){res.writeHead(404);res.end();return;}
  res.writeHead(200,{'Content-Type':types[file.slice(file.lastIndexOf('.'))]||'application/octet-stream','Cache-Control':'no-store'});
  res.end(readFileSync(file));
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
const port = server.address().port;
const browser = await puppeteer.launch({headless:true,args:['--no-sandbox','--disable-dev-shm-usage','--window-size=720,1280','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
const page = await browser.newPage();
await page.setViewport({width:720,height:1280,deviceScaleFactor:1});
await page.evaluateOnNewDocument(s=>{window.__STORY=s;},story);
page.on('pageerror',e=>console.error('[pageerror]',e.message));
await page.goto(`http://127.0.0.1:${port}/index.html`,{waitUntil:'load',timeout:30000});
await page.waitForFunction('window.__ready===true',{timeout:30000});
mkdirSync(resolve(process.cwd(),outDir),{recursive:true});
for (const t of times.map(Number)) {
  const t0=Date.now();
  await page.evaluate(tt=>window.renderFrame(tt),t);
  const buf=await page.screenshot({type:'png'});
  const p=resolve(process.cwd(),outDir,`t${t.toFixed(2)}.png`);
  writeFileSync(p,buf); console.log(p,`${Date.now()-t0}ms`);
}
await browser.close(); server.close();
