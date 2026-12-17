(() => {
  const get = id => document.getElementById(id);
  const region = get('regional-state');
  const edition = JSON.parse(get('regional-state-data').textContent);
  const scene = get('canvas');
  const art = get('stateShape');
  const phone = matchMedia('(max-width:519px)');
  const reduced = matchMedia('(prefers-reduced-motion:reduce)');
  const pinSymbol = '<svg viewBox="0 0 16 20" aria-hidden="true"><path fill="currentColor" fill-rule="evenodd" d="M8 0C3.7 0 .5 3.2.5 7.4c0 5 7.5 12.6 7.5 12.6s7.5-7.6 7.5-12.6C15.5 3.2 12.3 0 8 0Zm0 4a3.2 3.2 0 1 0 0 6.4A3.2 3.2 0 1 0 8 4Z"/></svg>';
  const arrow = '<svg viewBox="0 0 24 16" aria-hidden="true"><path stroke="currentColor" stroke-width="2.1" fill="none" d="M1 8h21m-7-6 7 6-7 6"/></svg>';
  let filter = region.dataset.sport, visible = [], selected = 0;
  let pinsReady = false;
  function onCard(link,story){
    link.href=story.onCard;
    if (story.event) link.title='View this story on '+story.event;
    link.dataset.regionalAction=story.eventPath ? 'open_event' : 'open_article';
    return link;
  }
  function linkPin(index) {
    for(const node of scene.querySelectorAll('[data-link]')) {
      const hot=String(index).split(',').some(i=>node.dataset.link.split(',').includes(i));
      node.classList.toggle(node.matches('.ticket')?'linked':'hot',hot);
      if(node.matches('.pin-label')) node.setAttribute('aria-pressed',String(hot));
    }
  }
  function attach(node,index) {
    node.dataset.link=index;
    if(phone.matches) return;
    node.addEventListener('mouseenter',()=>linkPin(index));
    node.addEventListener('mouseleave',()=>linkPin(-1));
    node.addEventListener('focusin',()=>linkPin(index));
    node.addEventListener('focusout',()=>linkPin(-1));
  }
  function ticket(story,index) {
    const card=document.createElement('div');
    card.className='ticket';
    card.dataset.sport=story.sport.toLowerCase();
    card.innerHTML='<span class="ticket-top"><span class="station">'+pinSymbol+
      '<span></span></span><span class="sport"></span></span><a class="headline"></a>'+
      '<span class="ticket-bottom"><time></time><a class="to-event"><span></span>'+arrow+'</a></span>';
    card.querySelector('.station span').textContent=story.city || edition.name;
    if (!story.city) card.querySelector('.station svg').remove();
    card.querySelector('.sport').textContent=story.sport;
    card.querySelector('time').textContent=story.date;
    const headline=onCard(card.querySelector('.headline'),story);
    headline.textContent=story.title;
    headline.classList.toggle('long',story.title.length>62);
    const event=card.querySelector('.to-event');
    if (story.eventPath) {
      event.href=story.eventPath;
      event.title='Open event page · '+story.event;
      event.setAttribute('aria-label',event.title);
      event.querySelector('span').textContent=story.event;
    } else {
      event.remove();
    }
    attach(card,index);
    return card;
  }
  function makeWire(index, x,y,endX,endY) {
    const dir=Math.sign(endX-x);
    const bend=Math.min(Math.abs(endX-x)*.66,Math.abs(endY-y)*.8);
    const elbow=x+dir*bend;
    // Round just the corner, keeping the last stretch level with the card.
    const length=Math.hypot(bend,endY-y);
    const inset=Math.min(9,length/3,Math.abs(endX-elbow)/2);
    const t=length ? inset/length : 0;
    const path=`M${x} ${y} L${elbow-dir*bend*t} ${endY-(endY-y)*t} Q${elbow} ${endY} ${elbow+dir*inset} ${endY} H${endX}`;
    const routes=get('routes');
    const delay=45+routes.childElementCount/2*28;
    for(const kind of ['road-shadow','road']){
      const road=document.createElementNS('http://www.w3.org/2000/svg','path');
      road.setAttribute('class',kind);
      road.setAttribute('d',path);
      road.setAttribute('pathLength','1');
      road.style.animationDelay=delay+'ms';
      if(kind==='road') road.dataset.link=index;
      routes.append(road);
    }
  }
  function layoutPins(reveal=false){
    if(!pinsReady || !visible.length) return;
    const layer=get('points');
    const active=layer.contains(document.activeElement)?document.activeElement:null;
    layer.replaceChildren();
    get('routes').replaceChildren();
    get('routes').classList.toggle('drawing',reveal);
    const frame=layer.getBoundingClientRect();
    const transform=art.getScreenCTM();
    if(!transform)return;
    get('press').setAttribute('patternTransform','scale('+(1/transform.a)+')');
    const center=get('stateCenter').getBoundingClientRect();
    const groups=[], cityLabels=new Map();
    visible.forEach((story,index)=>{
      if (!Number.isFinite(story.x) || !Number.isFinite(story.y)) return;
      const pt=new DOMPoint(story.x,story.y).matrixTransform(transform);
      const x=pt.x-frame.left, y=pt.y-frame.top;
      // Keep neighboring pins selectable even on narrow screens.
      let group=groups.find(pt=>Math.hypot(pt.x-x,pt.y-y)<(phone.matches?22:pt.ids.length>1?21:14));
      if(!group){group={x,y,ids:[]};groups.push(group)}
      group.ids.push(index);
      if(phone.matches){
        if(!cityLabels.has(story.city)) cityLabels.set(story.city,{side:story.side,ids:[],group});
        cityLabels.get(story.city).ids.push(index);
      }else{
        const anchor=scene.querySelector('.ticket[data-link="'+index+'"]');
        const edge=anchor.getBoundingClientRect();
        const landing=Math.min(edge.bottom-frame.top-15,Math.max(edge.top-frame.top+edge.height*.5,center.top-frame.top+12));
        makeWire(index,group.x,group.y,(story.side==='left'?edge.right:edge.left)-frame.left,landing);
      }
    });
    for(const [city,item] of cityLabels){
      const {side,ids,group}=item;
      const column=[...cityLabels.values()].filter(p=>p.side===side);
      const label=textNode('button',city,'pin-label '+side);
      let part=(column.indexOf(item)+.5)/column.length;
      if(column.length===1 && center.width<=220) part=side==='left' ? .28 : .72;
      const y=center.top-frame.top+center.height*part;
      label.style.top=y+'px';
      label.onclick=()=>ids.length>1?openCluster(ids):selectPhoneStory(ids[0]);
      label.dataset.link=ids.join(',');
      layer.append(label);
      const edge=label.getBoundingClientRect();
      makeWire(ids.join(','),group.x,group.y,(side==='left'?edge.right:edge.left)-frame.left,y);
    }
    for(const {x,y,ids} of groups){
      const multi=ids.length>1, story=visible[ids[0]];
      const dot=textNode(multi||phone.matches?'button':'a',multi?ids.length:'','dot'+(multi?' bundle':''));
      dot.style.left=x+'px';dot.style.top=y+'px';
      const cities=[...new Set(ids.map(index=>visible[index].city))].join(', ');
      dot.setAttribute('aria-label',multi ? ids.length+' stories · '+cities : story.city+' · '+story.title);
      if(multi)dot.onclick=()=>openCluster(ids);
      else if(phone.matches)dot.onclick=()=>selectPhoneStory(ids[0]);
      else onCard(dot,story);
      if(phone.matches)dot.tabIndex=-1;
      attach(dot,ids.join(','));
      layer.append(dot);
    }
    // A ticket may already be hovered or focused when its line is first drawn.
    const linked=scene.querySelector('.ticket.linked');
    if(phone.matches)linkPin(selected);
    else if(linked)linkPin(linked.dataset.link);
    if(active){
      const first=active.dataset.link.split(',')[0];
      const target=[...layer.children].find(el=>el.matches('.dot')===active.matches('.dot')&&el.dataset.link.split(',').includes(first));
      target?.focus({preventScroll:true});
    }
  }
  const blocks = ['stories','events'];
  const pageSize = 4;
  const dateLabel = new Intl.DateTimeFormat('en-US', {month:'short',day:'numeric',year:'numeric'});
  const sportName = sport => sport === 'mma' ? 'MMA' : 'Boxing';
  const asDate = day => new Date(day+'T12:00:00');
  function textNode(tag, value, className) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    node.textContent = value;
    return node;
  }
  function dayLabel(entry){
    if (!entry.day) return '';
    const start = asDate(entry.day);
    if (!entry.end || entry.day === entry.end) return dateLabel.format(start);
    return dateLabel.formatRange(start,asDate(entry.end));
  }
  function listing(entry, type, lead) {
    const story = type === 'stories';
    const row = document.createElement('li');
    row.className = story ? 'story-item' : 'event-item';
    const content = document.createElement('div');
    const metadata = document.createElement('div');
    metadata.className = story ? 'story-meta' : 'event-meta';
    const sport = sportName(entry.sport);
    metadata.append(textNode('b',sport,'discipline '+entry.sport));
    const title = document.createElement('h3');
    const link = textNode('a',entry.title,'row-link');
    if(story)onCard(link,entry);
    else {
      link.href=entry.link;
      link.dataset.regionalAction='open_event';
    }
    const label = dayLabel(entry);
    if(story){
      metadata.append(textNode('b',entry.kind));
      const date = textNode('time',label);
      date.dateTime = entry.day;
      metadata.append(date);
    }else{
      const start = asDate(entry.day);
      const badge = document.createElement('time');
      badge.className = 'event-date';
      badge.dateTime = entry.day;
      badge.setAttribute('aria-label',label);
      badge.append(textNode('b',start.toLocaleString('en-US',{month:'short'})),
                   textNode('strong',start.getDate()),
                   textNode('small',start.getFullYear()));
      row.append(badge);
      const weekday = start.toLocaleString('en-US',{weekday:'long'});
      const details = [entry.end !== entry.day ? label : weekday,entry.bouts.replace(' listed','')].filter(Boolean);
      metadata.append(textNode('span',details.join(' · ')));

    }
    title.append(link);
    content.append(metadata,title);
    if (story && lead && entry.summary) content.append(textNode('p',entry.summary));
    if (!story && entry.venue) content.append(textNode('p',entry.venue));
    row.append(content);
    row.insertAdjacentHTML('beforeend',arrow);
    return row;
  }
  function searchText(value) {
    return value.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();
  }
  function renderBlock(type, page=0){
    const block=get(type);
    const query=searchText(block.querySelector('input').value);
    const items=type==='stories' ? archive : edition.events;
    const rows=items.filter(entry=>{
      if(entry.sport!==filter) return false;
      if(!query) return true;
      const index=searchText([entry.title,entry.venue,entry.event,entry.kind,entry.summary,entry.city,entry.body,dayLabel(entry),entry.sport].join(' '));
      return query.split(' ').every(term=>index.includes(term));
    });
    const lastPage = Math.max(0, Math.ceil(rows.length / pageSize) - 1);
    page = Math.min(lastPage, Math.max(0, page));
    const first = page * pageSize;
    const list = block.querySelector('.digest-list');
    const batch = rows.slice(first,first+pageSize);
    list.replaceChildren(...batch.map((entry,i)=>listing(entry,type,i===0)));
    const empty = block.querySelector('.digest-empty');
    empty.hidden = rows.length>0;
    if(!rows.length){
      const sport = sportName(filter)+' ';
      empty.textContent=query ? 'No matches. Try another name or clear the search.' :
        type==='stories' ? 'You’re caught up on '+sport+'stories in '+edition.name+'.' :
        'No upcoming '+sport+'events listed in '+edition.name+'.';
    }
    const pager=block.querySelector('.pager');
    pager.hidden=rows.length<=pageSize;
    block.dataset.page=page;
    pager.querySelector('span').textContent=rows.length ? (first+1)+'–'+(first+batch.length)+' of '+rows.length : '';
    pager.querySelector('[data-step="-1"]').disabled=page===0;
    pager.querySelector('[data-step="1"]').disabled=page===lastPage;
  }
  function jumpTo(type) {
    const target=get(type);
    target.querySelector('h2').focus({preventScroll:true});
    target.scrollIntoView({block:'start',behavior:reduced.matches?'instant':'smooth'});
  }
  function clearSearch(block) {
    block.querySelector('input').value='';
    block.querySelector('.search-row').hidden=true;
    block.querySelector('[aria-expanded]').setAttribute('aria-expanded','false');
  }
  for(const type of blocks){
    const block=get(type);
    const toggle=block.querySelector('[aria-expanded]');
    const input=block.querySelector('input');
    const search=block.querySelector('.search-row');
    toggle.addEventListener('click',()=>{
      if(search.hidden){
        search.hidden=false;
        toggle.setAttribute('aria-expanded','true');
        input.focus({preventScroll:true});
      }else{
        clearSearch(block);
        renderBlock(type);
      }
    });
    input.addEventListener('keydown',e=>{
      if(e.key==='Escape'){
        e.preventDefault();
        clearSearch(block);
        renderBlock(type);
        toggle.focus();
        rememberMap(); // keyboard dismissal
      }
    });
    input.addEventListener('input',()=>renderBlock(type));
    for(const button of block.querySelectorAll('[data-step]')){
      button.addEventListener('click',()=>{
        const step=Number(button.dataset.step);
        const currentPage=Number(block.dataset.page);
        renderBlock(type,currentPage+step);
        // Keep both columns stationary when the new headlines are already visible.
        if(block.getBoundingClientRect().top < get('toolbar').getBoundingClientRect().bottom-1){
          jumpTo(type);
        }else if(button.disabled){
          block.querySelector('h2').focus({preventScroll:true});
        }
      });
    }
    get(type+'Jump').addEventListener('click',()=>jumpTo(type));
  }
  function setSport(kind) {
    if(kind===filter)return;
    const top = get('toolbar').getBoundingClientRect().bottom;
    const inLists = get('below').getBoundingClientRect().top < Math.max(top+30,innerHeight*.48);
    const activeList = get('events').getBoundingClientRect().top < Math.max(top+30,innerHeight*.48) ? 'events' : 'stories';
    showStories(kind);
    if(inLists) get(activeList).scrollIntoView({block:'start'});
    document.dispatchEvent(new CustomEvent('hotdog:regional-sport', {
      detail: {sport: kind, method: 'click'}
    }));
  }

  // The initial six are editorial picks. Fill later spreads with a mix of cities.
  const spreadSize = 6;
  let spreads=[], spreadIndex=0, archive=[];
  function stateSpreads(){
    archive = edition.stories;
    const eligible = archive.filter(story => story.sport === filter);
    const byLink = new Map(eligible.map(story => [story.link, story]));
    const top = edition.featured.map(path => byLink.get(path)).filter(Boolean);
    const featured = new Set(top.map(story => story.link));
    const pool = eligible.filter(story => !featured.has(story.link));
    const count = Math.ceil((top.length+pool.length)/spreadSize);
    const pages = Array.from({length:count},(_,i)=>i===0?top:[]);
    // Spread out later stories from the same cities, keeping the opening picks intact.
    const firstOpen=pages.findIndex(batch=>batch.length<spreadSize);
    if(firstOpen>=0){
      const batch=pages[firstOpen];
      while (pool.length && batch.length<spreadSize){
        const choice=pool.findIndex(item=>!batch.some(pick=>pick.city===item.city));
        if(choice<0)break;
        batch.push(pool.splice(choice,1)[0]);
      }
    }
    while(pool.length){
      for(const batch of pages){
        if(!pool.length)break;
        if(batch.length===spreadSize)continue;
        const choice=pool.findIndex(item=>!batch.some(other=>item.city===other.city));
        batch.push(pool.splice(Math.max(0,choice),1)[0]);
      }
    }
    return pages.map(batch=>{
      const allPicked=batch.every(entry=>entry.side);
      const ordered=allPicked?batch:batch.sort((a,b)=>(a.y??Infinity)-(b.y??Infinity)||(a.x??Infinity)-(b.x??Infinity));
      return ordered.map((entry,i)=>({
        ...entry,sport:sportName(entry.sport),date:dayLabel(entry),
        side:allPicked?entry.side:(i%2?'right':'left')
      }));
    });
  }
  const prevMap=get('mapPrev'), nextMap=get('mapNext');
  prevMap.innerHTML=arrow;
  function mapOffset(){
    return spreads.slice(0,spreadIndex).reduce((sum,group)=>sum+group.length,0);
  }
  function updateMapNav(){
    const total=spreads.reduce((sum,batch)=>sum+batch.length,0);
    const single=phone.matches;
    get('mapPager').hidden=single ? total<=1 : spreads.length<2;
    const first=mapOffset()+(single?selected:0)+1;
    const end=single ? first : first+visible.length-1;
    const range=first===end ? first : first+'–'+end;
    get('mapProgress').innerHTML=total?'<b>'+range+'</b> of '+total:'';
    prevMap.setAttribute('aria-label',single?'Previous story':'Previous map stories');
    nextMap.innerHTML=(end===total?'Start over':single?'Next story':'More stories')+arrow;
  }
  function turnMap(direction){
    if(!spreads.length)return;
    const prior=spreadIndex;
    // A city-balanced group can be shorter than six, even in the middle.
    const step=selected+direction;
    if(phone.matches && step>=0 && step<visible.length){
      selected=step;
    }else{
      spreadIndex=(spreadIndex+direction+spreads.length)%spreads.length;
      selected=phone.matches && direction<0?spreads[spreadIndex].length-1:0;
    }
    visible=spreads[spreadIndex];
    if(phone.matches && prior===spreadIndex) selectPhoneStory(selected);
    else renderPins();
    rememberMap(); // arrows and swipes
    if(!reduced.matches){
      const tickets=scene.querySelectorAll('.ticket:not([hidden])');
      tickets.forEach((el,i)=>el.animate(
        [{opacity:.32},{opacity:1}],
        {duration:190,delay:i*18,easing:'ease-out',fill:'backwards'}
      ));
    }
  }
  prevMap.onclick=()=>turnMap(-1);
  nextMap.onclick=()=>turnMap(1);
  get('mapPager').addEventListener('keydown',e=>{
    if(e.key!=='ArrowLeft' && e.key!=='ArrowRight')return;
    e.preventDefault();
    turnMap(e.key==='ArrowRight'?1:-1);
  });
  let touchStart;
  get('phoneStory').addEventListener('touchstart',e=>{
    touchStart=e.touches.length===1?e.touches[0]:null;
  },{passive:true});
  get('phoneStory').addEventListener('touchend',e=>{
    if(!touchStart || get('mapPager').hidden)return;
    const dx=e.changedTouches[0].clientX-touchStart.clientX;
    const dy=e.changedTouches[0].clientY-touchStart.clientY;
    touchStart=null;
    if(Math.abs(dx)>45 && Math.abs(dx)>Math.abs(dy)*1.6) turnMap(dx<0?1:-1);
  },{passive:true});
  function selectPhoneStory(index){
    selected=index;
    for(const item of get('phoneStory').children) item.hidden=Number(item.dataset.link)!==index;
    linkPin(index);
    updateMapNav();
  }
  const cityReader=get('cityReader');
  get('closeCities').onclick=()=>cityReader.close();
  cityReader.addEventListener('click',e=>{
    if(e.target===cityReader)cityReader.close();
  });
  function openCluster(indices){
    const cities=[...new Set(indices.map(index=>visible[index].city))];
    get('cityTitle').textContent=cities.length===1 ? cities[0]+' stories' : 'Nearby stories';
    get('cityList').replaceChildren(...indices.map(index=>{
      const entry=visible[index];
      const item=textNode('li','','story-item');
      const head=document.createElement('h3');
      const link=onCard(textNode('a',entry.title,'row-link'),entry);
      link.addEventListener('click',event=>{
        if(event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
        if(phone.matches)selectPhoneStory(index);
        cityReader.close();
      });
      head.append(link);
      const body=document.createElement('div');
      const meta=textNode('div','','story-meta');
      meta.append(textNode('b',entry.city),textNode('span',entry.sport,'discipline '+entry.sport.toLowerCase()),textNode('time',entry.date));
      body.append(meta,head);
      item.append(body);
      item.insertAdjacentHTML('beforeend',arrow);
      return item;
    }));
    cityReader.showModal();
    cityReader.scrollTop=0;
  }

  function showStories(kind){
    filter=kind;
    selected=0;
    spreadIndex=0;
    spreads=stateSpreads();
    visible=spreads[0]||[];
    for(const button of document.querySelectorAll('[data-filter]')){
      button.setAttribute('aria-pressed',String(filter===button.dataset.filter));
    }
    scene.classList.toggle('no-pins',visible.length===0);
    for(const type of blocks) renderBlock(type);
    renderPins();
  }
  function renderPins(reveal=true) {
    get('routes').replaceChildren();
    get('points').replaceChildren();
    get('leftStories').replaceChildren();
    get('rightStories').replaceChildren();
    get('phoneStory').replaceChildren();
    visible.forEach((story,index)=>{
      const column=phone.matches ? 'phoneStory' : story.side+'Stories';
      const item=ticket(story,index);
      item.hidden=phone.matches && index!==selected;
      get(column).append(item);
    });
    updateMapNav();
    layoutPins(reveal);
  }
  for(const button of document.querySelectorAll('[data-filter]'))button.onclick=()=>setSport(button.dataset.filter);
  let sizeFrame;
  let wasPhone=phone.matches;
  window.addEventListener('resize',()=>{
    cancelAnimationFrame(sizeFrame);
    sizeFrame=requestAnimationFrame(()=>{
      const switched=wasPhone!==phone.matches;
      wasPhone=phone.matches;
        // Height-only changes (including a phone keyboard) must not replace focused links.
      if(!switched){layoutPins();return;}
      const active=document.activeElement;
      const card=active.closest('.ticket');
      const keep=card || active.closest('#points');
      if(card && phone.matches)selected=Number(card.dataset.link);
      renderPins(false);
      if(keep){
        const next=scene.querySelector('.ticket[data-link="'+selected+'"] '+(active.matches('.to-event')?'.to-event':'.headline'));
        next?.focus({preventScroll:true});
      }
    });
  });
  // Save the UI on its own history entry. Drop stale state when switching regions.
  function rememberMap(){
    const lists={};
    for(const id of blocks){
      const section=get(id);
      lists[id]={
        expanded:!section.querySelector('.search-row').hidden,
        search:section.querySelector('input').value,
        page:Number(section.dataset.page)
      };
    }
    const url=new URL(location.href);
    url.searchParams.set('sport',filter);
    const mapView={filter,spreadIndex,selected,lists,top:scrollY};
    try{history.replaceState({...history.state,mapView},'',url)}catch{}
  }
  function restoreMap(saved){
    spreadIndex=Math.min(saved.spreadIndex,Math.max(0,spreads.length-1));
    visible=spreads[spreadIndex]||[];
    selected=Math.min(saved.selected,Math.max(0,visible.length-1));
    renderPins();
    for(const type of blocks){
      const section=get(type), list=saved.lists[type];
      section.querySelector('.search-row').hidden=!list.expanded;
      section.querySelector('[aria-expanded]').setAttribute('aria-expanded',String(list.expanded));
      section.querySelector('input').value=list.search;
      renderBlock(type,list.page);
    }
    window.scrollTo(0,saved.top);
  }
  region.addEventListener('input',rememberMap);
  region.addEventListener('click',event=>{
    if(event.target.closest('button') && !event.target.closest('#mapPager'))rememberMap();
  });
  document.addEventListener('click',event=>{
    const link=event.target.closest('a[href]');
    if(!link || link.target==='_blank'||event.defaultPrevented||event.ctrlKey||event.shiftKey||event.altKey||event.metaKey)return;
    rememberMap(); // save before navigation

  });
  const box = get('goldState').getBBox();
  art.setAttribute('viewBox', [box.x, box.y, box.width, box.height].join(' '));
  showStories(filter);
  const saved = history.state?.mapView;
  if (saved?.filter === filter) restoreMap(saved);
  window.addEventListener('pagehide', rememberMap);
  function animateArrival() {
    let source;
    try {
      source = JSON.parse(sessionStorage.getItem('hotdog-state-transition'));
      sessionStorage.removeItem('hotdog-state-transition');
    } catch { return; }
    if (saved || reduced.matches || source?.path !== location.pathname || Date.now() - source.time > 5000) return;
    const target = get('goldState').getBoundingClientRect();
    if (!source.width || !target.width) return;
    const x = source.x - target.left - target.width / 2;
    const y = source.y - target.top - target.height / 2;
    const scale = source.width / target.width;
    const zoom = get('stateCenter').animate([
      {transform: `translate(${x}px, ${y}px) scale(${scale})`, opacity: .45},
      {transform: 'none', opacity: 1},
    ], {duration: 450, easing: 'cubic-bezier(.22,.8,.25,1)'});
    const finish = () => zoom.finish();
    scene.addEventListener('pointerdown', finish, {once: true, capture: true});
    scene.addEventListener('focusin', finish, {once: true});
    return zoom.finished.finally(() => {
      scene.removeEventListener('pointerdown', finish, true);
      scene.removeEventListener('focusin', finish);
    });
  }
  // getScreenCTM includes the zoom. Wait for the final shape and card positions
  // before measuring, including when a resize or sport change interrupts arrival.
  Promise.allSettled([animateArrival(), document.fonts.ready]).then(() => {
    pinsReady = true;
    layoutPins(!saved);
  });
})();
