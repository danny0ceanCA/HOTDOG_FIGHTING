(() => {
  const get = id => document.getElementById(id);
  const region = get('regional-state');
  const edition = JSON.parse(get('regional-state-data').textContent);
  const scene = get('canvas');
  const art = get('stateShape');
  const views = get('fight-views').querySelectorAll('[data-view-option]');
  const cityBill = get('cityBill'), poster = get('statePoster');
  let view = scene.dataset.view || 'map';
  let upcoming = [], cities = [], cityIndex = 0, posterIndex = 0;
  const phone = matchMedia('(max-width:519px)');
  const reduced = matchMedia('(prefers-reduced-motion:reduce)');
  const mapDateFormat = new Intl.DateTimeFormat('en-CA', {
    timeZone:'America/Los_Angeles', year:'numeric', month:'2-digit', day:'2-digit',
  });
  function todayOnMap() {
    const parts=Object.fromEntries(mapDateFormat.formatToParts(new Date()).map(
      ({type,value})=>[type,value],
    ));
    return [parts.year,parts.month,parts.day].join('-');
  }
  const pinSymbol = '<svg viewBox="0 0 16 20" aria-hidden="true"><path fill="currentColor" fill-rule="evenodd" d="M8 0C3.7 0 .5 3.2.5 7.4c0 5 7.5 12.6 7.5 12.6s7.5-7.6 7.5-12.6C15.5 3.2 12.3 0 8 0Zm0 4a3.2 3.2 0 1 0 0 6.4A3.2 3.2 0 1 0 8 4Z"/></svg>';
  const arrow = '<svg viewBox="0 0 24 16" aria-hidden="true"><path stroke="currentColor" stroke-width="2.1" fill="none" d="M1 8h21m-7-6 7 6-7 6"/></svg>';
  let filter = region.dataset.sport, visible = [], selected = 0;
  let pinsReady = false;
  function storyLink(link, story) {
    link.href = story.link;
    link.dataset.regionalAction = story.interview ? 'open_interview' : 'open_article';
    return link;
  }
  function storyActions(story) {
    const actions = textNode('div', '', 'map-story-actions');
    const action = story.video ? 'Watch interview' : story.interview ? 'Read interview' : 'Read article';
    actions.append(storyLink(textNode('a', action), story));
    if (story.eventPath && !story.video) {
      actions.append(eventLink(textNode('a', 'View event page'), story.eventPath));
    }
    return actions;
  }
  function eventLink(link, path) {
    link.href = path;
    link.dataset.regionalAction = 'open_event';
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
  const ticketDate = new Intl.DateTimeFormat('en-US',{month:'short',day:'2-digit'});
  const ticketWeekday = new Intl.DateTimeFormat('en-US',{weekday:'short'});
  function ticket(event,index) {
    const card=document.createElement('div');
    card.className='ticket';
    card.dataset.sport=event.sport;
    card.innerHTML='<div class="ticket-date"><time></time></div>'+
      '<span class="ticket-top"><span class="station">'+pinSymbol+
      '<span></span></span><span class="sport"></span></span><a class="headline"></a>'+
      '<span class="ticket-bottom"><span class="ticket-bouts"></span>'+arrow+'</span>';
    card.querySelector('.station span').textContent=event.city;
    card.querySelector('.sport').textContent=sportName(event.sport);
    const date=card.querySelector('time');
    const label=dayLabel(event);
    date.dateTime=event.day;
    date.setAttribute('aria-label',label);
    if(event.end && event.end!==event.day){
      date.className='date-range';
      date.textContent=label;
    }else{
      const start=asDate(event.day);
      date.append(textNode('b',ticketDate.format(start)),
                  textNode('small',ticketWeekday.format(start)+'\n'+start.getFullYear()));
    }
    // The cards are positioned by latitude, but their index is chronological.
    if(spreadIndex===0 && index<2){
      card.querySelector('.ticket-date').append(textNode('span',index?'On deck':'Next up'));
    }
    const headline=eventLink(card.querySelector('.headline'),event.link);
    headline.textContent=event.title;
    headline.setAttribute('aria-label',event.title+' · '+event.city+' · '+label);
    headline.classList.toggle('long',event.title.length>62);
    card.querySelector('.ticket-bouts').textContent=event.bouts || (event.lineup?.failed ? 'Check failed' : 'Lineup pending');
    attach(card,index);
    return card;
  }
  function makeWire(index, x,y,endX,endY, vertical=false) {
    // In the paired phone layout the tickets sit below the pins.
    if(vertical)[x,y,endX,endY]=[y,x,endY,endX];
    const dir=Math.sign(endX-x);
    const bend=Math.min(Math.abs(endX-x)*.66,Math.abs(endY-y)*.8);
    const elbow=x+dir*bend;
    // Round just the corner, keeping the last stretch level with the card.
    const length=Math.hypot(bend,endY-y);
    const inset=Math.min(9,length/3,Math.abs(endX-elbow)/2);
    const t=length ? inset/length : 0;
    const coords=(a,b)=>vertical ? b+' '+a : a+' '+b;
    const path=`M${coords(x,y)} L${coords(elbow-dir*bend*t,endY-(endY-y)*t)} Q${coords(elbow,endY)} ${coords(elbow+dir*inset,endY)} L${coords(endX,endY)}`;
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
    if(!pinsReady || !upcoming.length) return;
    const layer=get('points');
    const active=layer.contains(document.activeElement)?document.activeElement:null;
    layer.replaceChildren();
    get('routes').replaceChildren();
    get('routes').classList.toggle('drawing',reveal);
    const frame=layer.getBoundingClientRect();
    const transform=art.getScreenCTM();
    if(!transform?.a)return;
    get('press').setAttribute('patternTransform','scale('+(1/transform.a)+')');
    if(view!=='map'){
      const events=view==='city'?cities[cityIndex]:[upcoming[posterIndex]];
      const event=events[0];
      if(!hasLocation(event) || (view==='poster' && region.dataset.regionalState==='ca'))return;
      const point=new DOMPoint(event.x,event.y).matrixTransform(transform);
      const x=point.x-frame.left, y=point.y-frame.top;
      if(view==='city'){
        const edge=cityBill.getBoundingClientRect();
        if(phone.matches) makeWire(0,x,y,x,edge.top-frame.top);
        else makeWire(0,x,y,edge.left-frame.left,edge.top-frame.top+edge.height/2);
      }
      const dot=textNode('span',events.length>1?events.length:'','dot view-dot'+(events.length>1?' bundle':''));
      dot.setAttribute('aria-hidden','true');
      dot.style.left=x+'px';
      dot.style.top=y+'px';
      layer.append(dot);
      return;
    }
    const center=get('stateCenter').getBoundingClientRect();
    const groups=[], cityLabels=new Map();
    visible.forEach((event,index)=>{
      const pt=new DOMPoint(event.x,event.y).matrixTransform(transform);
      const x=pt.x-frame.left, y=pt.y-frame.top;
      // Keep neighboring pins selectable even on narrow screens.
      let group=groups.find(pt=>Math.hypot(pt.x-x,pt.y-y)<(phone.matches?22:pt.ids.length>1?21:14));
      if(!group){group={x,y,ids:[]};groups.push(group)}
      group.ids.push(index);
      if(phonePair()){
        const edge=scene.querySelector('.ticket[data-link="'+index+'"]').getBoundingClientRect();
        makeWire(index,group.x,group.y,edge.left-frame.left+edge.width/2,edge.top-frame.top,true);
      }else if(phone.matches){
        if(!cityLabels.has(event.city)) cityLabels.set(event.city,{side:event.side,ids:[],group});
        cityLabels.get(event.city).ids.push(index);
      }else{
        const anchor=scene.querySelector('.ticket[data-link="'+index+'"]');
        const edge=anchor.getBoundingClientRect();
        const landing=Math.min(edge.bottom-frame.top-15,Math.max(edge.top-frame.top+edge.height*.5,center.top-frame.top+12));
        makeWire(index,group.x,group.y,(event.side==='left'?edge.right:edge.left)-frame.left,landing);
      }
    });
    for(const [city,item] of cityLabels){
      const {side,ids,group}=item;
      const column=[...cityLabels.values()].filter(p=>p.side===side).sort((a,b)=>a.group.y-b.group.y);
      const label=textNode('button',city,'pin-label '+side);
      let part=(column.indexOf(item)+.5)/column.length;
      if(column.length===1 && center.width<=220) part=side==='left' ? .28 : .72;
      const y=center.top-frame.top+center.height*part;
      label.style.top=y+'px';
      label.onclick=()=>ids.length>1?openCluster(ids):selectPhoneEvent(ids[0]);
      label.dataset.link=ids.join(',');
      layer.append(label);
      const edge=label.getBoundingClientRect();
      makeWire(ids.join(','),group.x,group.y,(side==='left'?edge.right:edge.left)-frame.left,y);
    }
    for(const {x,y,ids} of groups){
      const multi=ids.length>1, event=visible[ids[0]];
      const carousel=phone.matches && !phonePair();
      const dot=textNode(multi||carousel?'button':'a',multi?ids.length:'','dot'+(multi?' bundle':''));
      dot.style.left=x+'px';dot.style.top=y+'px';
      const cities=[...new Set(ids.map(index=>visible[index].city))].join(', ');
      dot.setAttribute('aria-label',multi ? ids.length+' events · '+cities : event.city+' · '+event.title);
      if(multi)dot.onclick=()=>openCluster(ids);
      else if(carousel)dot.onclick=()=>selectPhoneEvent(ids[0]);
      else eventLink(dot,event.link);
      if(carousel)dot.tabIndex=-1;
      attach(dot,ids.join(','));
      layer.append(dot);
    }
    // A ticket may already be hovered or focused when its line is first drawn.
    const linked=scene.querySelector('.ticket.linked');
    if(phone.matches && !phonePair())linkPin(selected);
    else if(linked)linkPin(linked.dataset.link);
    if(active){
      const first=active.dataset.link.split(',')[0];
      const target=[...layer.children].find(el=>el.matches('.dot')===active.matches('.dot')&&el.dataset.link.split(',').includes(first));
      target?.focus({preventScroll:true});
    }
  }
  const blocks = ['stories','events'];
  const storyBlock = get('stories');
  const categories = storyBlock.querySelectorAll('[data-coverage]');
  let coverage = storyBlock.querySelector('[data-coverage][aria-pressed=true]').dataset.coverage;
  let storyViews = {};
  const storyKey = () => filter + '-' + coverage;
  const eventBlock = get('events');
  const periods = eventBlock.querySelectorAll('[data-period]');
  let period = eventBlock.dataset.regionalSection;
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
    if(story)storyLink(link,entry);
    else eventLink(link,entry.link);
    const label = dayLabel(entry);
    if(story){
      metadata.append(textNode('b',entry.kind));
      if (label) {
        const date = textNode('time',label);
        date.dateTime = entry.day;
        metadata.append(date);
      }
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
    if (story && entry.video) {
      const context = [entry.guest, entry.event].filter(Boolean).join(' · ');
      if (context) content.append(textNode('p', context));
    }
    if (story && lead) {
      if (entry.summary) content.append(textNode('p', entry.summary));
      content.append(storyActions(entry));
    }
    if (!story && entry.venue) content.append(textNode('p',entry.venue));
    if (!story && entry.lineup) {
      const {label, checked, failed} = entry.lineup;
      const status = [label];
      if (checked) status.push('Last checked ' + dateLabel.format(asDate(checked)));
      if (failed) status.push('Check failed ' + dateLabel.format(asDate(failed)));
      content.append(textNode('p',status.join(' · ')));
    }
    row.append(content);
    if (!story || !lead) row.insertAdjacentHTML('beforeend', arrow);
    return row;
  }
  function searchText(value) {
    return value.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();
  }
  function storyRows(){
    // Keep the full written feed, including reported interviews. Videos live only in Interviews.
    const stories = edition.stories.filter(entry => entry.sport === filter);
    const lists = {
      articles: stories.filter(entry => !entry.video),
      interviews: stories.filter(entry => entry.interview)
    };
    for(const button of categories){
      button.setAttribute('aria-pressed',String(coverage===button.dataset.coverage));
      button.querySelector('span').textContent=lists[button.dataset.coverage].length;
    }
    storyBlock.dataset.regionalSection=coverage==='interviews' ? 'interviews' : 'coverage';
    return lists[coverage];
  }
  function eventRows(){
    const cutoff = mapDay > edition.mapFrom ? mapDay : edition.mapFrom;
    const events = edition.events.filter(entry=>entry.sport===filter);
    const ended = events.filter(entry=>entry.end<cutoff).sort((a,b)=>b.end.localeCompare(a.end));
    const lists = {
      upcoming: events.filter(entry=>entry.end>=cutoff),
      past: ended.concat(edition.pastEvents.filter(entry=>entry.sport===filter))
    };
    for(const button of periods){
      button.setAttribute('aria-pressed',String(period===button.dataset.period));
      button.querySelector('span').textContent=lists[button.dataset.period].length;
    }
    eventBlock.dataset.regionalSection=period;
    get('eventsTitle').textContent=period==='past' ? 'Past events' : 'Upcoming events';
    return lists[period];
  }
  function renderBlock(type, page=0){
    const block=get(type);
    const query=searchText(block.querySelector('input').value);
    const items=type==='stories' ? storyRows() : eventRows();
    const rows=items.filter(entry=>{
      if(!query) return true;
      const index=searchText([entry.title,entry.venue,entry.event,entry.kind,entry.guest,entry.role,entry.summary,entry.city,entry.body,dayLabel(entry),entry.sport].join(' '));
      return query.split(' ').every(term=>index.includes(term));
    });
    const lastPage = Math.max(0, Math.ceil(rows.length / pageSize) - 1);
    page = Math.min(lastPage, Math.max(0, page));
    const first = page * pageSize;
    const list = block.querySelector('.digest-list');
    const batch = rows.slice(first,first+pageSize);
    list.replaceChildren(...batch.map((entry,i)=>listing(entry,type,i===0)));
    list.hidden=!rows.length;
    list.scrollTop=0;
    const empty = block.querySelector('.digest-empty');
    empty.hidden = rows.length>0;
    if(!rows.length){
      const sport = sportName(filter)+' ';
      empty.textContent=query ? 'No matches. Try another name or clear the search.' :
        type==='stories' ? 'No '+sport+coverage+' published in '+edition.name+' yet.' :
        'No '+period+' '+sport+'events listed in '+edition.name+'.';
    }
    const pager=block.querySelector('.pager');
    block.dataset.page=page;
    pager.querySelector('span').textContent=rows.length ? (first+1)+'–'+(first+batch.length)+' of '+rows.length : '0 results';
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
  }
  function listView(type){
    const block=get(type);
    return {
      expanded:!block.querySelector('.search-row').hidden,
      search:block.querySelector('input').value,
      page:Number(block.dataset.page)
    };
  }
  function restoreList(type,{expanded=false,search='',page=0}={}){
    const block=get(type);
    block.querySelector('.search-row').hidden=!expanded;
    block.querySelector('[aria-expanded]').setAttribute('aria-expanded',String(expanded));
    block.querySelector('input').value=search;
    renderBlock(type,page);
  }
  for(const button of categories){
    button.addEventListener('click',()=>{
      if(coverage===button.dataset.coverage)return;
      storyViews[storyKey()]=listView('stories');
      coverage=button.dataset.coverage;
      restoreList('stories',storyViews[storyKey()]);
    });
  }
  function selectPeriod(next){
    if(next===period)return;
    period=next;
    renderBlock('events');
  }
  for(const button of periods){
    button.addEventListener('click',()=>selectPeriod(button.dataset.period));
  }
  get('eventsJump').addEventListener('click',()=>jumpTo('events'));
  function setSport(kind) {
    if(kind===filter)return;
    const top = get('toolbar').getBoundingClientRect().bottom;
    // An empty map is short enough to show the lists while the user is still
    // at the view switcher. Only follow the lists after scrolling past it.
    const inLists = scene.getBoundingClientRect().top < top-1 &&
      get('below').getBoundingClientRect().top < Math.max(top+30,innerHeight*.48);
    const activeList = get('events').getBoundingClientRect().top < Math.max(top+30,innerHeight*.48) ? 'events' : 'stories';
    showSport(kind);
    if(inLists) get(activeList).scrollIntoView({block:'start'});
    document.dispatchEvent(new CustomEvent('hotdog:regional-sport', {
      detail: {sport: kind, method: 'click'}
    }));
  }

  const spreadSize = 6;
  let spreads=[], spreadIndex=0;
  const northToSouth = (a,b) => a.y-b.y || a.x-b.x;
  let mapDay = todayOnMap();
  function upcomingMapEvents(){
    const cutoff=mapDay>edition.mapFrom ? mapDay : edition.mapFrom;
    return edition.events.filter(event=>event.sport===filter && event.day>=cutoff);
  }
  const hasLocation = event => Number.isFinite(event.x) && Number.isFinite(event.y);
  function stateSpreads(){
    const events = upcoming.filter(hasLocation);
    const pages = [];
    for(let i=0; i<events.length; i+=spreadSize){
      const batch = events.slice(i,i+spreadSize);
      // Keep the phone carousel in date order and distribute pins by latitude.
      const sides = new Map([...batch].sort(northToSouth).map((event,index)=>[
        event, index%2?'right':'left',
      ]));
      pages.push(batch.map(event=>({...event, side:sides.get(event)})));
    }
    return pages;
  }
  const prevMap=get('mapPrev'), nextMap=get('mapNext');
  function phonePair(){
    return phone.matches && spreads.length===1 && visible.length===2;
  }
  prevMap.innerHTML=arrow;
  function mapOffset(){
    return spreads.slice(0,spreadIndex).reduce((sum,group)=>sum+group.length,0);
  }
  function updateMapNav(){
    const total=spreads.reduce((sum,batch)=>sum+batch.length,0);
    const single=phone.matches && !phonePair();
    get('mapPager').hidden=single ? total<=1 : spreads.length<2;
    const first=mapOffset()+(single?selected:0)+1;
    const end=single ? first : first+visible.length-1;
    const range=first===end ? first : first+'–'+end;
    get('mapProgress').innerHTML=total?'<b>'+range+'</b> of '+total:'';
    prevMap.setAttribute('aria-label',single?'Previous event':'Previous map events');
    nextMap.innerHTML=(end===total?'Start over':single?'Next event':'More events')+arrow;
  }
  function turnMap(direction){
    if(refreshMapDate())return;
    if(!spreads.length)return;
    const prior=spreadIndex;
    const step=selected+direction;
    if(phone.matches && step>=0 && step<visible.length){
      selected=step;
    }else{
      spreadIndex=(spreadIndex+direction+spreads.length)%spreads.length;
      selected=phone.matches && direction<0?spreads[spreadIndex].length-1:0;
    }
    visible=spreads[spreadIndex];
    if(phone.matches && prior===spreadIndex) selectPhoneEvent(selected);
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
  get('phoneEvent').addEventListener('touchstart',e=>{
    touchStart=e.touches.length===1?e.touches[0]:null;
  },{passive:true});
  get('phoneEvent').addEventListener('touchend',e=>{
    if(!touchStart || get('mapPager').hidden)return;
    const dx=e.changedTouches[0].clientX-touchStart.clientX;
    const dy=e.changedTouches[0].clientY-touchStart.clientY;
    touchStart=null;
    if(Math.abs(dx)>45 && Math.abs(dx)>Math.abs(dy)*1.6) turnMap(dx<0?1:-1);
  },{passive:true});
  function selectPhoneEvent(index){
    selected=index;
    for(const item of get('phoneEvent').children) item.hidden=Number(item.dataset.link)!==index;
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
    get('cityTitle').textContent=cities.length===1 ? 'Events in '+cities[0] : 'Nearby events';
    get('cityList').replaceChildren(...indices.map(index=>{
      const entry=visible[index];
      const item=textNode('li','','story-item');
      const head=document.createElement('h3');
      const link=eventLink(textNode('a',entry.title,'row-link'),entry.link);
      link.addEventListener('click',event=>{
        if(event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
        if(phone.matches && !phonePair())selectPhoneEvent(index);
        cityReader.close();
      });
      head.append(link);
      const body=document.createElement('div');
      const meta=textNode('div','','story-meta');
      meta.append(textNode('b',entry.city),textNode('span',sportName(entry.sport),'discipline '+entry.sport),textNode('time',dayLabel(entry)));
      body.append(meta,head);
      item.append(body);
      item.insertAdjacentHTML('beforeend',arrow);
      return item;
    }));
    cityReader.showModal();
    cityReader.scrollTop=0;
  }

  // Group the same city's dates together, in order of its next card.
  // Listings without a verified map point keep their original venue text.
  function groupCities(events){
    const groups=new Map();
    for(const event of events){
      const city=event.city || '';
      if(!groups.has(city)) groups.set(city,[]);
      groups.get(city).push(event);
    }
    return [...groups.values()];
  }
  function renderCity(){
    const cards=cities[cityIndex], first=cards[0];
    const location=first.city ? first.city+', '+region.dataset.regionalState.toUpperCase() : edition.name;
    const sharedTitle=cards.every(card=>card.title===first.title);
    const sharedVenue=first.venue && cards.every(card=>card.venue===first.venue);
    const count=cards.length+' '+sportName(filter)+(cards.length===1?' event':' events');
    const top=textNode('div','','city-kicker');
    top.innerHTML=pinSymbol;
    top.append(textNode('span',sharedTitle ? location : edition.name),textNode('strong',count));
    cityBill.replaceChildren(top,textNode('h2',sharedTitle ? first.title : first.city || 'Other locations'));
    if(sharedVenue && first.venue!==location)cityBill.append(textNode('p',first.venue));
    const list=textNode('div','','city-dates');
    for(const card of cards){
      const date=asDate(card.day);
      const link=eventLink(textNode('a','','city-date'),card.link);
      const stamp=textNode('time',String(date.getDate()).padStart(2,'0'));
      stamp.dateTime=card.day;
      stamp.setAttribute('aria-label',dayLabel(card));
      const info=textNode('span','','city-details');
      const range=card.end && card.day!==card.end;
      if(sharedTitle){
        info.append(textNode('b',range ? dayLabel(card) : date.toLocaleString('en-US',{month:'long',year:'numeric'})));
      }else{
        stamp.prepend(textNode('small',date.toLocaleString('en-US',{month:'short'})));
        info.append(textNode('b',card.title));
      }
      if(!sharedVenue && card.venue)info.append(textNode('span',card.venue));
      const when=sharedTitle || !range ? date.toLocaleString('en-US',{weekday:'long'}) : dayLabel(card);
      const status=card.bouts || card.lineup?.label || 'Lineup pending';
      info.append(textNode('small',when+' · '+status));
      link.append(stamp,info);
      link.insertAdjacentHTML('beforeend',arrow);
      list.append(link);
    }
    cityBill.append(list);
    cityBill.scrollTop=0;
    get('cityPager').hidden=cities.length<2;
    get('cityProgress').textContent=(cityIndex+1)+' of '+cities.length;
  }
  function renderPoster(){
    const card=upcoming[posterIndex], date=asDate(card.day);
    const lead=poster.querySelector('.poster-lead');
    const title=lead.querySelector('h2');
    const when=lead.querySelector('time');
    const order=posterIndex===0 ? 'Up next' : posterIndex===1 ? 'On deck' : 'Coming up';
    lead.querySelector('.poster-kicker').textContent=order+' / '+edition.name+' '+sportName(filter);
    title.textContent=card.title;
    title.dataset.size=card.title.length>44?'small':card.title.length>25?'medium':card.title.length>14?'large':'display';
    when.dateTime=card.day;
    when.textContent=card.end && card.day!==card.end ? dayLabel(card) :
      date.toLocaleString('en-US',{weekday:'long',month:'long',day:'numeric',year:'numeric'});
    lead.querySelector('p').textContent=card.venue || card.city || edition.name;
    eventLink(lead.querySelector('a'),card.link);
    get('posterPrev').hidden=get('posterNext').hidden=upcoming.length<=2;
    const start=posterIndex-posterIndex%2;
    const choices=get('posterChoices');
    // Keep focus on the date button when changing the featured event.
    if(choices.dataset.start!==String(start)){
      choices.dataset.start=start;
      choices.replaceChildren(...upcoming.slice(start,start+2).map((event,i)=>{
        const button=textNode('button','');
        button.type='button';
        const stamp=textNode('time',asDate(event.day).toLocaleString('en-US',{month:'short',day:'2-digit'}));
        stamp.dateTime=event.day;
        const duplicate=upcoming.some(other=>other!==event && other.city===event.city && other.day===event.day);
        button.append(stamp,textNode('span',duplicate ? event.title : event.city || event.title));
        button.setAttribute('aria-label',dayLabel(event)+' · '+event.title+' · '+(event.city || edition.name));
        button.onclick=()=>choosePoster(start+i);
        return button;
      }));
    }
    [...choices.children].forEach((button,i)=>button.setAttribute('aria-pressed',String(posterIndex===start+i)));
  }
  function choosePoster(index){
    if(refreshMapDate() || posterIndex===index)return;
    posterIndex=(index+upcoming.length)%upcoming.length;
    renderPoster();
    layoutPins();
    rememberMap();
  }
  function changeCity(step){
    if(refreshMapDate())return;
    cityIndex=(cityIndex+step+cities.length)%cities.length;
    renderCity();
    layoutPins(true);
    rememberMap();
  }
  get('cityPrev').onclick=()=>changeCity(-1);
  get('cityNext').onclick=()=>changeCity(1);
  get('posterPrev').onclick=()=>choosePoster(posterIndex-1);
  get('posterNext').onclick=()=>choosePoster(posterIndex+1);
  for(const button of views) button.onclick=()=>{
    view=button.dataset.viewOption;
    if(!refreshMapDate())renderPins();
    rememberMap();
  };
  function showSport(kind){
    const switching=kind!==filter;
    if(switching)storyViews[storyKey()]=listView('stories');
    mapDay=todayOnMap();
    filter=kind;
    selected=0;
    spreadIndex=0;
    cityIndex=posterIndex=0;
    delete get('posterChoices').dataset.start;
    upcoming=upcomingMapEvents();
    cities=groupCities(upcoming);
    spreads=stateSpreads();
    visible=spreads[0]||[];
    for(const button of document.querySelectorAll('[data-filter]')){
      button.setAttribute('aria-pressed',String(filter===button.dataset.filter));
    }
    if(switching)restoreList('stories',storyViews[storyKey()]);
    else renderBlock('stories',Number(storyBlock.dataset.page)||0);
    renderBlock('events');
    renderPins();
  }
  function renderPins(reveal=true) {
    get('routes').replaceChildren();
    get('points').replaceChildren();
    get('leftEvents').replaceChildren();
    get('rightEvents').replaceChildren();
    get('phoneEvent').replaceChildren();
    scene.dataset.view=view;
    scene.classList.toggle('paired',view==='map' && phonePair());
    for(const button of views)button.setAttribute('aria-pressed',String(view===button.dataset.viewOption));
    const empty=!(view==='map'?visible.length:upcoming.length);
    scene.classList.toggle('no-pins',empty);
    get('mapEmpty').hidden=!empty;
    get('mapPager').hidden=true;
    get('citySchedule').hidden=empty || view!=='city';
    poster.hidden=empty || view!=='poster';
    if(empty){
      get('mapEmpty').textContent=upcoming.length
        ? 'See Upcoming Events below for cards without a mapped city.'
        : 'No upcoming '+sportName(filter)+' events listed in '+edition.name+'.';
      return;
    }
    if(view!=='map'){
      if(view==='city')renderCity();
      else renderPoster();
      layoutPins(reveal);
      return;
    }
    const tickets=visible.map((event,index)=>({event,index}));
    if(!phone.matches)tickets.sort((a,b)=>northToSouth(a.event,b.event));
    for(const {event,index} of tickets){
      const column=phone.matches ? 'phoneEvent' : event.side+'Events';
      const item=ticket(event,index);
      item.hidden=phone.matches && !phonePair() && index!==selected;
      get(column).append(item);
    }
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
      if(!switched || view!=='map'){layoutPins();return;}
      const active=document.activeElement;
      const card=active.closest('.ticket');
      const keep=card || active.closest('#points');
      if(card && phone.matches)selected=Number(card.dataset.link);
      renderPins(false);
      if(keep){
        const next=scene.querySelector('.ticket[data-link="'+selected+'"] .headline');
        next?.focus({preventScroll:true});
      }
    });
  });
  // Save the UI on its own history entry. Drop stale state when switching regions.
  function rememberMap(){
    const lists={};
    for(const id of blocks)lists[id]=listView(id);
    const url=new URL(location.href);
    url.searchParams.set('sport',filter);
    if(view==='map')url.searchParams.delete('view');
    else url.searchParams.set('view',view);
    if(coverage==='interviews')url.searchParams.set('coverage','interviews');
    else url.searchParams.delete('coverage');
    if(period==='past'){
      url.searchParams.set('events','past');
      url.hash='events';
    }else{
      url.searchParams.delete('events');
      if(url.hash==='#events')url.hash='';
    }
    const mapView={mode:'events',filter,spreadIndex,selected,cityIndex,posterIndex,lists,storyViews,top:scrollY};
    try{history.replaceState({...history.state,mapView},'',url)}catch{}
  }
  function restoreMap(saved){
    if(saved.mode==='events'){
      cityIndex=Math.min(saved.cityIndex||0,Math.max(0,cities.length-1));
      posterIndex=Math.min(saved.posterIndex||0,Math.max(0,upcoming.length-1));
      spreadIndex=Math.min(saved.spreadIndex,Math.max(0,spreads.length-1));
      visible=spreads[spreadIndex]||[];
      selected=Math.min(saved.selected,Math.max(0,visible.length-1));
      renderPins();
    }
    storyViews=saved.storyViews||{};
    for(const type of blocks)restoreList(type,saved.lists[type]);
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
  showSport(filter);
  const saved = history.state?.mapView;
  if (saved?.filter === filter) restoreMap(saved);
  window.addEventListener('pagehide', rememberMap);
  function refreshMapDate(){
    if(todayOnMap()===mapDay)return false;
    showSport(filter);
    return true;
  }
  document.addEventListener('visibilitychange',()=>{
    if(!document.hidden)refreshMapDate();
  });
  window.addEventListener('pageshow',refreshMapDate);
  function animateArrival() {
    let source;
    try {
      source = JSON.parse(sessionStorage.getItem('hotdog-state-transition'));
      sessionStorage.removeItem('hotdog-state-transition');
    } catch { return; }
    if (view!=='map' || saved || reduced.matches || source?.path !== location.pathname || Date.now() - source.time > 5000) return;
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
