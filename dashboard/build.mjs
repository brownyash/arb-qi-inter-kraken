import {readFileSync,writeFileSync} from 'node:fs';
const dir=new URL('./',import.meta.url);
const engine=readFileSync(new URL('engine.mjs',dir),'utf8').replace(/^export /gm,'');
const ui=readFileSync(new URL('ui.mjs',dir),'utf8').replace(/^import .*\n/,'');
const html=readFileSync(new URL('index.html',dir),'utf8').replace('<script type="module" src="./ui.mjs"></script>','<script type="module">\n'+engine+'\n'+ui+'\n</script>');
writeFileSync(process.argv[2]||'qi-kraken-dashboard.html',html);
