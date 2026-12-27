'use strict';
const $ = id => document.getElementById(id);
const ui = {fixture:null, dataset:null, index:0, timer:null, local:false, busy:false};
const label = {
 pending:'Chờ bắt đầu', working:'Đang làm', paused:'Tạm nghỉ nhiệm vụ', completed:'Hoàn thành',
 stopped:'Đã dừng', timed_out:'Hết ngân sách thời gian', rejected:'Không đạt', failed:'Thất bại',
 awaiting_tick:'Chờ khung đầu tiên', step_captured:'Đã ghi quan sát', acceptance_satisfied:'Đạt tiêu chí chấp nhận',
 requirements_not_met:'Chưa đủ điều kiện', lifecycle_stopped:'Vòng đời đã dừng', tick_budget:'Đã hết giới hạn tick',
 resting:'Đang nghỉ', task_started:'Bắt đầu nhiệm vụ', task_step_completed:'Ghi nhận bước',
 task_paused:'Tạm nghỉ nhiệm vụ', task_resumed:'Tiếp tục nhiệm vụ', task_completed:'Hoàn thành nhiệm vụ',
 task_stopped:'Dừng nhiệm vụ', task_timed_out:'Hết giới hạn tick', manager_stop:'Lệnh dừng của Manager',
 active:'Chu kỳ hoạt động', rest:'Nghỉ ngơi', resume:'Phục hồi hoạt động', replenish:'Bổ sung năng lượng',
 hydrate:'Bổ sung nước', seek_cooler_space:'Tìm môi trường dịu hơn', seek_warmer_space:'Tìm môi trường ấm hơn',
 warmth_unknown:'Chưa biết tín hiệu độ ấm', resource_depleted:'Cạn tài nguyên',
 baseline:'Quan sát ban đầu', recovery:'Quan sát khi hồi phục',
};
const translate = value => label[value] || value;
const text = (id,value) => { $(id).textContent = value; };
const element = (tag, content, cls) => {
 const el=document.createElement(tag); if(content!==undefined) el.textContent=content; if(cls) el.className=cls; return el;
};
const list = (id, items) => {
 $(id).replaceChildren(...items.map(([name,value])=>{
  const row=element('div'); row.append(element('dt',name),element('dd',value)); return row;
 }));
};
const badge=(id,value,cls='') => {text(id,value);$(id).className='badge '+cls;};
const sense = value => value===null || value===undefined ? 'Chưa biết' : String(value);
const presence = value => value===null || value===undefined ? 'Chưa biết' : value===1?'Có':'Không';
function stopPlayback(){
 if(ui.timer!==null) clearInterval(ui.timer); ui.timer=null; text('play','▶ Phát lại');
}
function updateControls(){
 const active=!!ui.dataset && !ui.busy, length=ui.dataset?.frames.length||1;
 $('scenario').disabled=!active;
 $('seek').disabled=!active; $('reset').disabled=!active||ui.index===0;
 $('prev').disabled=!active||ui.index===0;
 $('next').disabled=!active||ui.index>=length-1;
 $('end').disabled=!active||ui.index>=length-1;
 $('play').disabled=!active||length<=1;
 $('run').disabled=ui.busy||!ui.local;
}
function selectScenario(name,data=null){
 stopPlayback();
 ui.dataset=data||ui.fixture.scenarios[name];ui.index=0;
 $('seek').max=String(ui.dataset.frames.length-1);
 render();
}
function showFrame(i){
 if(!ui.dataset||ui.busy) return;
 ui.index=Math.max(0,Math.min(ui.dataset.frames.length-1,Number(i)||0));render();
 if(ui.index===ui.dataset.frames.length-1) stopPlayback();
}
function drawChart(frames){
 const svg=$('chart');svg.replaceChildren();
 const NS='http://www.w3.org/2000/svg';
 const add=(tag,attrs)=>{const el=document.createElementNS(NS,tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,String(v));svg.append(el);return el;};
 const x=i=>40+i*500/Math.max(1,ui.dataset.frames.length-1);
 const y=v=>160-(v/100)*140;
 for(const value of [0,25,50,75,100]){
  const yy=y(value);add('line',{x1:40,y1:yy,x2:540,y2:yy,stroke:'#3b5041','stroke-width':1});
  const t=add('text',{x:4,y:yy+4,fill:'#aabbb0','font-size':11});t.textContent=String(value);
 }
 for(const [key,color] of [['reserve','#c6ed9e'],['hydration','#71d8cd']]){
  const points=frames.map((frame,i)=>[x(i),y(frame.life.resources[key])]);
  add('polyline',{points:points.map(p=>p.join(',')).join(' '),fill:'none',stroke:color,'stroke-width':3,'stroke-linejoin':'round','stroke-linecap':'round','vector-effect':'non-scaling-stroke'});
  const last=points.at(-1);add('circle',{cx:last[0],cy:last[1],r:4,fill:color});
 }
 const latest=frames.at(-1).life.resources;
 svg.setAttribute('aria-label',`Tại khung ${ui.index}: dự trữ ${latest.reserve}, nước ${latest.hydration}. Đơn vị trừu tượng.`);
}
function render(){
 const d=ui.dataset, f=d.frames[ui.index], l=f.life, t=f.task;
 $('seek').value=String(ui.index);text('frame',`${ui.index} / ${d.frames.length-1}`);text('tick','Tick '+l.tick);
 badge('trace-status',d.replay_verified&&d.vault_verified?'Replay & kho nhớ đạt':'Chưa xác minh',d.replay_verified&&d.vault_verified?'':'warn');
 badge('life-status',l.stopped?'Đã dừng':l.states.resting?'Đang nghỉ':'Đang hoạt động',l.stopped?'danger':l.states.resting?'warn':'');
 for(const [id,val] of Object.entries({reserve:l.resources.reserve,hydration:l.resources.hydration,fatigue:l.states.fatigue,discomfort:l.states.discomfort})){text(id,val);$(id+'-bar').value=val;}
 drawChart(d.frames.slice(0,ui.index+1));
 list('senses',[['Độ ấm (đơn vị mô phỏng)',sense(l.senses.warmth)],['Nguồn thức ăn gần',presence(l.senses.food_near)],['Nguồn nước gần',presence(l.senses.water_near)],['Tín hiệu chào',presence(l.senses.greeting)],['Lần quan sát đã biết',l.states.observed]]);
 text('energy-total',l.totals.energy);text('water-total',l.totals.water);
 list('energy-ledger',[['Nguồn thức ăn',l.resources.food],['Dự trữ',l.resources.reserve],['Đã chuyển sang tiêu hao',l.resources.spent]]);
 list('water-ledger',[['Nguồn cấp',l.resources.supply],['Tài nguyên nước giữ lại',l.resources.hydration],['Trả về',l.resources.returned]]);
 badge('task-phase',translate(t.phase),['stopped','failed','rejected','timed_out'].includes(t.phase)?'danger':t.phase==='paused'?'warn':'');
 text('task-reason',translate(t.reason));text('task-count',`${t.completed_steps} / ${t.total_steps}`);
 $('task-progress').max=t.total_steps;$('task-progress').value=t.completed_steps;
 text('task-budget',`Còn ${t.remaining_work} bước · ngân sách ${d.proposal.tick_budget} tick`);
 $('steps').replaceChildren(...d.proposal.steps.map(name=>{
  const r=t.receipts.find(row=>row.step===name), el=element('article',undefined,'step');
  el.append(element('strong',translate(name)),element('p',r?`Tick ${r.tick} · Giá trị ${r.value} · observed`:'Chưa ghi nhận'));return el;
 }));
 const seen=new Set(t.receipts.map(r=>r.step));const memories=d.memories.filter(m=>seen.has(m.receipt.step));
 badge('memory-count',memories.length+' mục');
 $('memories').replaceChildren(...(memories.length?memories.map(m=>{
  const el=element('article',undefined,'memory');el.append(element('strong',translate(m.receipt.step)),element('p',`Tick ${m.receipt.tick} · ${m.receipt.field} = ${m.receipt.value}`),element('p','Quan sát: '+m.observed_state+' · Ký ức: '+m.memory_state),element('p','Replay: '+m.replay_state+' ('+m.replay_scope+')'),element('p','Nhớ lại: '+(m.recalled_steps.map(translate).join(', ')||'Chưa có')),element('p',m.abstained_external_fact?'Không khẳng định sự thật ngoài đời.':'—'));return el;
 }):[element('p','Chưa có biên nhận quan sát tại khung này.','empty')]));
 const rows=[];
 for(const frame of d.frames.slice(1,ui.index+1)){
  for(const event of frame.events)rows.push([frame.life.tick,'DCL-Life',translate(event)]);
  for(const event of frame.task_events)rows.push([event.tick,'DCL-Mission',translate(event.event)+(event.step?' · '+translate(event.step):'')]);
 }
 badge('event-count',rows.length+' sự kiện');
 $('event-rows').replaceChildren(...(rows.length?rows.reverse().map(row=>{const tr=element('tr');tr.append(...row.map(v=>element('td',v)));return tr;}):[(()=>{const tr=element('tr');const td=element('td','Chưa có sự kiện.');td.colSpan=3;tr.append(td);return tr;})()]));
 list('authority',[['Nguồn','Môi trường tổng hợp'],['Phạm vi',d.proposal.scope],['Chấp thuận','Bản ghi thử nghiệm local'],['Ngân sách',d.proposal.tick_budget+' tick / '+d.proposal.work_budget+' bước']]);
 text('verified',d.replay_verified&&d.vault_verified?'VM đã replay khớp; kho thử nghiệm xác minh thành công.':'Không có kết quả xác minh.');
 text('hash',d.trace_sha256);updateControls();
 document.dispatchEvent(new CustomEvent('sun:frame',{detail:{life:l,task:t,memories,events:f.events,trace_sha256:d.trace_sha256}}));
 text('notice',`Đang xem khung ${ui.index} trên ${d.frames.length-1}. ${l.stopped?'Vòng đời đã dừng trong kịch bản.':'Chỉ hiển thị dữ liệu mô phỏng.'}`);
}
async function start(){
 try{
  const response=await fetch('INTERFACE/sun_dashboard/fixture.json',{cache:'no-cache'});
  if(!response.ok)throw Error('HTTP '+response.status);
  const data=await response.json();
  if(data.format!=='sun-dashboard/0.1'||!data.scenarios?.recovery?.frames?.length||!data.scenarios?.stop?.frames?.length||!data.scenarios?.unknown?.frames?.length)throw Error('Không đúng định dạng');
  ui.fixture=data;selectScenario('recovery');
  if(['localhost','127.0.0.1','[::1]'].includes(location.hostname)){
   try{const res=await fetch('api/status',{cache:'no-store'});if(res.ok&&(await res.json()).mode==='local-sun-vm'){
    ui.local=true;$('run').hidden=false;document.dispatchEvent(new CustomEvent('sun:local')); text('mode','VM cục bộ · thử nghiệm');text('mode-detail','Có thể chạy lại DCL thật; kết quả vẫn là dữ liệu tổng hợp.');updateControls();
   }}catch(_){/* Static localhost is a valid viewer. */}
  }
 }catch(e){text('notice','Không tải được bản tái hiện: '+e.message);badge('trace-status','Lỗi dữ liệu','danger');}
}
$('scenario').addEventListener('change',()=>selectScenario($('scenario').value));
$('seek').addEventListener('input',()=>{stopPlayback();showFrame($('seek').value);});
$('reset').addEventListener('click',()=>{stopPlayback();showFrame(0);});
$('prev').addEventListener('click',()=>{stopPlayback();showFrame(ui.index-1);});
$('next').addEventListener('click',()=>{stopPlayback();showFrame(ui.index+1);});
$('end').addEventListener('click',()=>{stopPlayback();showFrame(ui.dataset.frames.length-1);});
$('play').addEventListener('click',()=>{
 if(ui.timer!==null){stopPlayback();return;}
 if(ui.index===ui.dataset.frames.length-1)showFrame(0);
 ui.timer=setInterval(()=>showFrame(ui.index+1),650);text('play','Ⅱ Dừng phát');
});
$('run').addEventListener('click',async()=>{
 if(!ui.local||ui.busy)return;
 stopPlayback();ui.busy=true;updateControls();text('notice','Đang chạy lại DCL-Life, Mission, DCVM và kiểm tra kho tạm…');
 try{
  const name=$('scenario').value;
  const res=await fetch('api/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({scenario:name})});
  if(!res.ok)throw Error('HTTP '+res.status);
  const data=await res.json();if(data.scenario!==name||!data.frames?.length)throw Error('Sai dữ liệu');
  ui.busy=false;selectScenario(name,data);
  text('notice','VM cục bộ đã chạy lại và kiểm chứng. Chọn Phát lại hoặc từng khung để quan sát.');
 }catch(e){ui.busy=false;updateControls();text('notice','Không chạy được VM: '+e.message);}
});
start();
