'use strict';
(() => {
 const $=id=>document.getElementById(id);
 const labels={hello:'Chào Mặt Trời',status:'Mặt Trời đang làm gì?',mission:'Nhiệm vụ ra sao?',memory:'Mặt Trời nhớ gì?',mild:'Môi trường dịu',warm:'Môi trường nóng',unknown:'Chưa biết điều kiện',stop:'Dừng phiên'};
 const state={frame:null,live:null,busy:false,last:'Chào cậu! Tui là Mặt Trời nè.',speechToken:null,voice:null,audio:null,audioUrl:null,speaking:false, disconnected:false};
 const speech=window.speechSynthesis;
 const phase = {
  pending:'Tui đang chờ bắt đầu nhiệm vụ quan sát.',working:'Tui đã ghi nhận một bước và đang thực hiện nhiệm vụ.',
  waiting:'Tui đang chờ điều kiện tiếp theo.',paused:'Tui đang tạm nghỉ nhiệm vụ, chờ hồi phục nghen.',
  completed:'Tui đã ghi nhận đủ bằng chứng và đạt tiêu chí nhiệm vụ rồi.',
  stopped:'Nhiệm vụ đã dừng, tui hổng báo hoàn thành.',timed_out:'Hết ngân sách thời gian mà chưa đạt, tui hổng báo thành công.',
  rejected:'Tiêu chí chưa đạt.',failed:'Nhiệm vụ có lỗi thực thi.'
 };
 function narrative(l){
  if(l.stopped)return 'Phiên thử nghiệm đã dừng. Không tiếp tục cho tới khi một phiên mới được tạo riêng.';
  if(l.states.resting)return 'Tui đang nghỉ để hồi phục nghen. Khi đủ điều kiện, tui mới hoạt động trở lại.';
  if(l.tick===0)return 'Tui đang sẵn sàng ở điểm bắt đầu.';
  if(l.senses.warmth===null)return 'Tui chưa biết tín hiệu độ ấm, nên hổng tự đoán.';
  return 'Tui đang hoạt động theo quy luật của mình.';
 }
 function bubble(who,message){
  const el=document.createElement('article');el.className='bubble '+(who==='user'?'user':'sun');
  const name=document.createElement('strong');name.textContent=who==='user'?'Cậu':(state.live?'Mặt Trời · phản hồi từ DCL':'Mặt Trời · giải thích bản xem lại');
  const p=document.createElement('p');p.textContent=message;el.append(name,p);$('talk-log').append(el);
  while($('talk-log').children.length>24)$('talk-log').firstElementChild.remove();
  $('talk-log').scrollTop=$('talk-log').scrollHeight;
 }
 function updateControls(){
  for(const b of document.querySelectorAll('[data-intent]')){
   const intent=b.dataset.intent, local=state.live?.status, clock=local?.clock?.state;
   const disabledMutation=local && ((local.life.stopped&&['hello','mild','warm','unknown','stop'].includes(intent))||
     (['fault','budget_exhausted'].includes(clock)&&['hello','mild','warm','unknown'].includes(intent)));
   b.disabled=state.speaking||state.busy||state.disconnected||!!disabledMutation;
  }
  $('talk-send').disabled=state.busy||state.speaking||state.disconnected;$('talk-input').disabled=state.busy||state.speaking||state.disconnected;
  $('speak').disabled=state.speaking||state.busy||!state.last||(!(state.voice&&state.speechToken)&&$('speech-voice').options.length===0);
  $('speech-stop').disabled=!state.speaking;
 }
 function updateLocal(result){
  state.live=result;state.disconnected=false;
  if('voice' in result)state.voice=result.voice;
  if('speech_token' in result)state.speechToken=result.speech_token;
  $('dialogue-mode').textContent='VM cục bộ · tương tác';
  $('human-status').textContent=narrative(result.status.life)+' '+phase[result.status.task.phase];
  $('live-signals').hidden=false;
  $('live-state').textContent='Phiên giao tiếp riêng: '+(result.status.life.stopped?'đã dừng':result.status.life.states.resting?'đang nghỉ':'đang hoạt động')+' · đã nhận '+result.status.frames_used+' khung mô phỏng.';
  $('talk-mode-note').textContent='Lời phản hồi dựa trên trạng thái VM cục bộ. Phòng kỹ thuật bên dưới vẫn là bản phát lại riêng, không phải trạng thái phiên giao tiếp. Không có LLM hoặc cảm biến thật.';
  if(result.status.clock){
   const c=result.status.clock;
   const label={running:'đồng hồ đang chạy',idle:'đang chờ',fault:'lỗi, đã ngừng đồng hồ',stopped:'đã dừng không thể tiếp tục',budget_exhausted:'hết ngân sách khung',closed:'đã đóng'}[c.state]||'không xác định';
   $('dialogue-mode').textContent='VM cục bộ · lưu bền vững';
   $('live-state').textContent='Mặt Trời • '+label+' · nhịp '+result.status.life.tick+' · '+result.status.frames_used+'/'+result.status.max_frames+' khung (lệnh dừng riêng).';
   const feed=result.status.environment?.feed;
   const source=feed==='recovery'?'Nước, thức ăn và độ ấm ảo theo lịch Phục hồi (không phải đo thật).':'Không cấp cảm nhận tự động: chưa biết.';
   $('talk-mode-note').textContent='Danh tính lưu trong SQLite, tiếp tục khi khởi động lại. '+source+' Nhịp mỗi '+c.interval_seconds+' giây; không bù khi tắt máy. Phòng kỹ thuật bên dưới vẫn là bản phát lại riêng. Không có cảm biến vật lý hay truy cập mạng.';
  }
  if(result.voice){$('speech-voice').hidden=true;$('voice-status').textContent=result.voice+'; chỉ phát khi cậu bấm Nghe.';}
  updateControls();
 }
 document.addEventListener('sun:frame',e=>{
  state.frame=e.detail;
  if(!state.live)$('human-status').textContent=narrative(e.detail.life)+' '+phase[e.detail.task.phase]+' (Bản xem lại.)';
 });
 document.addEventListener('sun:local',async()=>{
  try{
   const r=await fetch('api/dialogue/status',{cache:'no-store'});
   if(r.ok){const result=await r.json();updateLocal(result);state.last=result.reply;}
  }catch(_){/* Replay remains available. */}
 });
 let refreshing=false;
 async function refreshRuntime(){
  if(!state.live?.status.clock||state.busy||state.speaking||refreshing)return;
  refreshing=true;
  try{
   const r=await fetch('api/runtime/status',{cache:'no-store'});
   if(!r.ok)throw Error('HTTP '+r.status);
   const snapshot=await r.json();
   if(!state.busy&&!state.speaking){
    if(snapshot.status.entity_id!==state.live.status.entity_id)throw Error('Danh tính thay đổi');
    if(snapshot.status.frames_used>=state.live.status.frames_used)updateLocal(snapshot);
   }
  }catch(_){
   state.disconnected=true;
   $('dialogue-mode').textContent='Mất kết nối VM';
   $('live-state').textContent='Không xác minh được trạng thái mới. Không gửi lệnh cho tới khi kết nối lại.';
   updateControls();
  }finally{refreshing=false;}
 }
 setInterval(refreshRuntime,2000);
 function classify(text){
  const v=text.toLocaleLowerCase('vi').normalize('NFC').replace(/mặt trời/gu,'sun').trim().replace(/[.!?…]+$/u,'').trim();
  if(/^(xin )?chào( sun| cậu| bạn| nha| nghen)?$|^hello( sun)?$|^hi( sun)?$|^chào cậu nghen$/u.test(v))return 'hello';
  if(/^(sun )?(đang làm gì|làm gì|khỏe không|khoẻ không|tình trạng|sao rồi|đang nghỉ)( vậy| rồi| nè| sun)?$/u.test(v))return 'status';
  if(/^(sun )?(nhiệm vụ( ra sao| như thế nào| tới đâu)?|đã xong chưa|xong chưa)$/u.test(v))return 'mission';
  if(/^(sun )?(nhớ gì|ký ức|có nhớ gì không|nhớ được gì)$/u.test(v))return 'memory';
  return null;
 }
 function replayReply(intent){
  if(!state.frame)return 'Tui chưa tải được dữ liệu thực thi.';
  const f=state.frame;
  if(intent==='hello')return 'Chào cậu nghen! Đây là bản công khai xem lại, nên lời chào này chưa tạo tín hiệu mới cho thực thể.';
  if(intent==='status')return narrative(f.life)+' Đây là khung mô phỏng đã ghi.';
  if(intent==='mission')return (phase[f.task.phase]||'Tui chưa biết kết quả nhiệm vụ.')+' Đây là lịch sử đã ghi.';
  if(intent==='memory')return f.memories.length?'Có biên nhận quan sát trong kho ký ức thử nghiệm. Chỉ kết quả replay đã được xác minh, không phải sự thật ngoài đời.':'Chưa có biên nhận ở khung đang xem, cậu ơi.';
  return 'Chức năng gửi tín hiệu chỉ mở ở phiên VM cục bộ.';
 }
 async function ask(intent,question){
  if(state.busy||state.speaking||state.disconnected)return;
  bubble('user',question);
  if(!intent){const m='Tui mới hỗ trợ một số câu hỏi về bản thân, nhiệm vụ và ký ức. Cậu thử một nút gợi ý nghen.';bubble('sun',m);state.last=m;state.speechToken=null;updateControls();return;}
  if(intent==='stop' && (!state.live || !window.confirm('Dừng hẳn phiên mô phỏng cục bộ này? Không thể tiếp tục phiên đã dừng.')))return;
  if(!state.live){const m=replayReply(intent);bubble('sun',m);state.last=m;state.speechToken=null;updateControls();return;}
  state.busy=true;updateControls();
  try{
   const res=await fetch('api/dialogue',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({intent,expected_trace_sha256:state.live.status.trace_sha256})});
   const reply=await res.json();
   if(!res.ok)throw Error(reply.error||('HTTP '+res.status));
   updateLocal(reply);state.last=reply.reply;bubble('sun',reply.reply);
  }catch(e){
   state.speechToken=null;
   bubble('sun','Chưa nhận được phản hồi hợp lệ từ VM. Cậu tải lại trạng thái nếu cần. '+e.message);
  }finally{state.busy=false;updateControls();if(state.live?.status.clock)void refreshRuntime();}
 }
 document.querySelectorAll('[data-intent]').forEach(b=>b.addEventListener('click',()=>ask(b.dataset.intent,labels[b.dataset.intent])));
 $('talk-form').addEventListener('submit',e=>{e.preventDefault();const v=$('talk-input').value.trim();if(!v)return;$('talk-input').value='';ask(classify(v),v);});
 function updateVoices(){
  const voices=speech?speech.getVoices().filter(v=>/^vi([-_]|$)/i.test(v.lang)&&v.localService):[];
  const select=$('speech-voice'),old=select.value;
  select.replaceChildren(...voices.map(v=>{const opt=document.createElement('option');opt.value=v.voiceURI;opt.textContent=v.name;return opt;}));
  if(voices.some(v=>v.voiceURI===old))select.value=old;
  select.hidden=!!state.voice||voices.length===0;
  if(!state.voice)$('voice-status').textContent=voices.length?'Giọng Việt cục bộ trên thiết bị · chưa xác nhận Tây Nam Bộ.':'Thiết bị chưa cung cấp giọng Việt cục bộ. Có thể cài giọng Nam thử nghiệm trên máy riêng.';
  updateControls();
 }
 function clearAudio(){
  if(state.audio){state.audio.pause();state.audio=null;}
  if(state.audioUrl){URL.revokeObjectURL(state.audioUrl);state.audioUrl=null;}
  if(speech)speech.cancel();
  state.speaking=false;updateControls();
 }
 async function say(){
  if(state.speaking||state.busy||!state.last)return;
  state.speaking=true;updateControls();
  if(state.voice && state.speechToken){
   try{
    const result=await fetch('api/dialogue/speak',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({speech_token:state.speechToken})});
    if(!result.ok)throw Error('HTTP '+result.status);
    if(!state.speaking)return;
    state.audioUrl=URL.createObjectURL(await result.blob());state.audio=new Audio(state.audioUrl);
    state.audio.onended=clearAudio;state.audio.onerror=clearAudio;
    await state.audio.play();
   }catch(e){clearAudio();$('voice-status').textContent='Không phát được giọng thử nghiệm: '+e.message;}
   return;
  }
  const voice=speech?speech.getVoices().find(v=>v.voiceURI===$('speech-voice').value&&v.localService):null;
  if(!voice){clearAudio();return;}
  const utterance=new SpeechSynthesisUtterance(state.last);utterance.lang='vi-VN';utterance.voice=voice;utterance.rate=.95;utterance.onend=clearAudio;utterance.onerror=clearAudio;speech.speak(utterance);
 }
 if(speech)speech.addEventListener('voiceschanged',updateVoices);
 $('speech-voice').addEventListener('change',updateControls);
 $('speak').addEventListener('click',say);$('speech-stop').addEventListener('click',clearAudio);
 updateVoices();
})();
