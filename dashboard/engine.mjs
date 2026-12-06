export const ASSETS = new Set(['BTC','ETH','EUR','USD','GBP','CHF','CAD','AUD','JPY','USDC','EURC']);
const CASH = new Set(['EUR','USD','GBP','CHF','CAD','AUD','JPY','USDC','EURC']);
export const DEFAULTS={amount:1000,cryptoBps:80,fxBps:20,bufferBps:2,maxAge:10000,maxLegs:4,anchor:'EUR'};
export function parse(raw) {
  // Preserve wire decimal strings for Kraken's top-ten CRC32.
  return JSON.parse(raw,(k,v,c)=> (k==='price'||k==='qty')&&typeof v==='number'? (c?.source ?? String(v)):v);
}
export function checksum(bids,asks){
  const digits=x=>String(x).replace('.','').replace(/^0+/,'');
  const str=[...asks.slice(0,10),...bids.slice(0,10)].map(l=>digits(l.price)+digits(l.qty)).join('');
  let crc=-1; for(let i=0;i<str.length;i++){crc^=str.charCodeAt(i);for(let j=0;j<8;j++)crc=(crc>>>1)^((crc&1)?0xedb88320:0);}
  return (crc^-1)>>>0;
}
export function updateBook(previous,d,snapshot,now=Date.now()){
  if(!snapshot&&!previous)return null;
  const merge=(old,updates,sign)=>{
    const m=new Map((snapshot?[]:old).map(x=>[Number(x.price),x]));
    for(const x of updates||[]){const p=Number(x.price),q=Number(x.qty);if(!Number.isFinite(p)||p<=0||!Number.isFinite(q)||q<0)throw Error('Invalid book');if(q===0)m.delete(p);else m.set(p,x);}
    return Array.from(m.values()).sort((a,b)=>sign*(Number(a.price)-Number(b.price))).slice(0,10);
  };
  const bids=merge(previous?.bids||[],d.bids,-1),asks=merge(previous?.asks||[],d.asks,1);
  if(!bids.length||!asks.length||Number(bids[0].price)>=Number(asks[0].price)||checksum(bids,asks)!==Number(d.checksum))return null;
  return {bids,asks,at:now,exchangeTime:d.timestamp||null};
}
export function eligible(p){return p.status==='online'&&ASSETS.has(p.base)&&ASSETS.has(p.quote);}
export function cycles(markets,anchor,maxLegs=4){
  const g=new Map();for(const p of markets.values()){for(const [a,b] of [[p.base,p.quote],[p.quote,p.base]]){if(!g.has(a))g.set(a,new Map());g.get(a).set(b,p.symbol);}}
  const out=[];function walk(nodes,legs){const last=nodes.at(-1);for(const [dst,symbol] of g.get(last)||[]){if(dst===anchor){if(legs.length>=2)out.push({nodes:[...nodes,anchor],legs:[...legs,{src:last,dst,symbol}]});}else if(!nodes.includes(dst)&&legs.length+1<maxLegs)walk([...nodes,dst],[...legs,{src:last,dst,symbol}]);}}
  walk([anchor],[]);return out;
}
export function convert(p,b,src,input,fee,buffer=0){
  if(!(input>0)||!b)return null;
  const sell=src===p.base, levels=sell?b.bids:b.asks;
  let remaining=input,baseQty=0,quoteQty=0;
  for(const l of levels){const price=Number(l.price),qty=Number(l.qty),take=Math.min(qty,sell?remaining:remaining/price);
    baseQty+=take;quoteQty+=take*price;remaining-=sell?take:take*price;if(remaining<input*1e-10)break;}
  if(remaining>input*1e-9||baseQty<Number(p.qty_min||0)||quoteQty<Number(p.cost_min||0))return null;
  return {side:sell?'SELL':'BUY',input,output:(sell?quoteQty:baseQty)*(1-fee)*(1-buffer),vwap:quoteQty/baseQty,baseQty,feeBps:fee*10000};
}
export function evaluate(route,markets,books,cfg,now=Date.now()){
  const {amount,cryptoBps,fxBps,bufferBps,maxAge}=cfg;
  let net=amount,gross=amount,mid=amount,age=0;const details=[];
  for(const l of route.legs){const p=markets.get(l.symbol),b=books.get(l.symbol);if(!p||!b||now-b.at>maxAge)return null;
    age=Math.max(age,now-b.at);
    const fee=(CASH.has(p.base)&&CASH.has(p.quote)?fxBps:cryptoBps)/10000;
    const n=convert(p,b,l.src,net,fee,bufferBps/10000),g=convert(p,b,l.src,gross,0);
    if(!n||!g)return null;
    const m=(Number(b.bids[0].price)+Number(b.asks[0].price))/2;
    mid*=l.src===p.base?m:1/m;net=n.output;gross=g.output;details.push({...l,...n});}
  return {...route,details,net,gross,mid,age,roi:(net/amount-1)*100,grossRoi:(gross/amount-1)*100,midRoi:(mid/amount-1)*100,pnl:net-amount};
}
export class Feed {
  constructor(onChange=()=>{}){this.onChange=onChange;this.markets=new Map();this.books=new Map();this.subscribed=new Set();this.status='Connecting';this.updates=0;this.bad=0;this.last=0;this.delay=1000;this.closed=false;}
  start(){if(this.closed)return;this.status='Connecting';this.onChange();const ws=this.ws=new WebSocket('wss://ws.kraken.com/v2');
    ws.onopen=()=>{this.status='Discovering markets';this.last=Date.now();ws.send(JSON.stringify({method:'subscribe',params:{channel:'instrument'}}));this.onChange();};
    ws.onmessage=e=>{try{this.last=Date.now();const m=parse(e.data);
      if(m.channel==='instrument'){for(const p of m.data.pairs||[]){if(eligible(p)){this.markets.set(p.symbol,p);}else{this.markets.delete(p.symbol);this.books.delete(p.symbol);}}
        const symbols=[...this.markets.keys()].filter(s=>!this.subscribed.has(s));for(let i=0;i<symbols.length;i+=10){const group=symbols.slice(i,i+10);group.forEach(s=>this.subscribed.add(s));ws.send(JSON.stringify({method:'subscribe',params:{channel:'book',symbol:group,depth:10,snapshot:true}}));}}
      if(m.channel==='book'){for(const d of m.data){if(!this.markets.has(d.symbol))continue;const b=updateBook(this.books.get(d.symbol),d,m.type==='snapshot');if(!b){this.bad++;this.books.delete(d.symbol);ws.close();return;}this.books.set(d.symbol,b);this.updates++;this.status='Streaming';this.delay=1000;}}
      if(m.success===false){this.status='Subscription error: '+String(m.error||'unknown');}
      this.onChange();
    }catch(e){this.status='Feed error';ws.close();}};
    ws.onerror=()=>{this.status='Connection error';this.onChange();};
    ws.onclose=()=>{this.books.clear();this.markets.clear();this.subscribed.clear();this.status=this.closed?'Stopped':'Disconnected · retrying';this.onChange();if(!this.closed){this.timer=setTimeout(()=>this.start(),this.delay);this.delay=Math.min(this.delay*2,30000);}};}
  stop(){this.closed=true;clearTimeout(this.timer);this.ws?.close();}
}
