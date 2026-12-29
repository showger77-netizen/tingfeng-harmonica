// Shared allowlist for GitHub Pages, Cloudflare Pages and Vercel.
import {cpSync, mkdirSync, readdirSync, readFileSync, writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';

process.chdir(fileURLToPath(new URL('../',import.meta.url)));
const out='output/site';
const files=['index.html','style.css','manifest.webmanifest','听风口琴-单文件版.html',
  'README.md','SOURCES.md','LICENSE','.nojekyll',
  ...readdirSync('.').filter(f=>f.endsWith('.js')),
  ...readdirSync('assets').map(f=>'assets/'+f)];
mkdirSync(out,{recursive:true});
const digest=createHash('sha256');
for(const file of files.sort()){
  cpSync(file,out+'/'+file);
  digest.update(file).update(readFileSync(file));
}
// Generate a new cache name whenever a deployed file changes.
const sw=readFileSync('sw.js','utf8');
const version=digest.digest('hex').slice(0,16);
const worker=sw.replace(/const version='[^']+';/,"const version='"+version+"';");
if(worker===sw)throw Error('Could not version the service worker');
writeFileSync(out+'/sw.js',worker);
console.log('Staged',files.length,'files in',out,'version',version);
