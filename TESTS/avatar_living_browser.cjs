const {chromium}=require('playwright');
const fs=require('fs'), path=require('path'), assert=require('assert/strict');
(async()=>{
 const browser=await chromium.launch({...(process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH}:{}),headless:true,args:['--no-sandbox','--disable-dev-shm-usage','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-gpu-sandbox']});
 const pg=await browser.newPage({viewport:{width:1400,height:900}});
 const errors=[];pg.on('pageerror',e=>errors.push(e.message));pg.on('console',m=>{if(m.type()==='error')console.log('CONSOLE ERR',m.text());});
 if(process.env.DOTS_THREE_DIR) await pg.route('https://cdn.jsdelivr.net/npm/three@0.170.0/**',async route=>{
   const rel=new URL(route.request().url()).pathname.split('/three@0.170.0/')[1];
   const file=path.join(process.env.DOTS_THREE_DIR,rel);
   await route.fulfill({status:200,contentType:'application/javascript',headers:{'Access-Control-Allow-Origin':'*'},body:fs.readFileSync(file)});
 });
 await pg.addInitScript(()=>{
   const voiceState={calls:0, canceled:0, micStarts:0, local:true, utterance:null};
   window.__testVoice=voiceState;
   class MockRecognition { start(){voiceState.micStarts++;} abort(){} }
   Object.defineProperty(window,"SpeechRecognition",{value:MockRecognition,configurable:true});
   Object.defineProperty(window,"webkitSpeechRecognition",{value:MockRecognition,configurable:true});
   Object.defineProperty(window,"speechSynthesis",{configurable:true,value:{
     getVoices:()=>[{lang:"vi-VN",localService:false,name:"Remote"},...(voiceState.local?[{lang:"vi-VN",localService:true,name:"Local"}]:[])],
     speak:u=>{voiceState.calls++;voiceState.utterance=u;voiceState.voice=u.voice?.name;u.onstart?.();},
     cancel:()=>voiceState.canceled++
   }});
   Object.defineProperty(window,"SpeechSynthesisUtterance",{configurable:true,value:class {constructor(t){this.text=t;}}});
 });
 await pg.goto(process.env.DOTS_URL || 'http://127.0.0.1:8765/',{waitUntil:'domcontentloaded'});
 await pg.waitForFunction(()=>window.__DOTS_RIG_SNAPSHOT?.().active,{timeout:20000});
 await pg.waitForTimeout(500);
 const snap=()=>pg.evaluate(()=>window.__DOTS_RIG_SNAPSHOT());
 console.log('INITIAL',await snap());
 if(process.env.DOTS_SCREENSHOTS) await pg.screenshot({path:path.join(process.env.DOTS_SCREENSHOTS,'dots-living-front.png')});
 assert.equal(await pg.evaluate(()=>window.__testVoice.micStarts),0);
 await pg.locator('#btnMic').click();assert.equal(await pg.evaluate(()=>window.__testVoice.micStarts),0);
 await pg.evaluate(()=>{window.__testVoice.local=false;});
 await pg.locator('#btnSpeak').click();await pg.waitForTimeout(180);
 assert.equal(await pg.evaluate(()=>window.__testVoice.calls),0);
 assert.equal((await snap()).speaking,false);
 await pg.evaluate(()=>{window.__testVoice.local=true;});
 await pg.locator('#btnSpeak').click();await pg.waitForTimeout(300);
 assert.equal(await pg.evaluate(()=>window.__testVoice.voice),'Local');assert.equal((await snap()).speaking,true);
 await pg.evaluate(()=>window.__testVoice.utterance.onend?.());
 await pg.locator('#btnCloseEyes').click();await pg.waitForTimeout(500);console.log('CLOSED',await snap());
 assert.equal((await snap()).morphs.blinkLeft,1);
 assert.deepEqual((await snap()).lids,[true,true]);
 if(process.env.DOTS_SCREENSHOTS) await pg.screenshot({path:path.join(process.env.DOTS_SCREENSHOTS,'dots-living-blink.png')});
 await pg.locator('#btnCloseEyes').click();await pg.locator('#btnOpenMouth').click();await pg.waitForTimeout(500);
 assert.ok((await snap()).morphs.jawOpen>.6);
 if(process.env.DOTS_SCREENSHOTS) await pg.screenshot({path:path.join(process.env.DOTS_SCREENSHOTS,'dots-living-open.png')});
 await pg.locator('#btnOpenMouth').click();await pg.locator('#btnWave').click();await pg.waitForFunction(()=>window.__DOTS_RIG_SNAPSHOT().elbow>1,{timeout:10000});
 console.log('WAVE',await snap());assert.ok((await snap()).elbow>1);
 if(process.env.DOTS_SCREENSHOTS) await pg.screenshot({path:path.join(process.env.DOTS_SCREENSHOTS,'dots-living-wave.png')});
 await pg.locator('#btnWave').click();await pg.locator('#btnNod').click();await pg.waitForTimeout(420);
 console.log('NOD',await snap());assert.ok((await snap()).head[0]>.025);
 await pg.locator('[data-tab="tab-style"]').click();
 await pg.locator('#btnPortrait').click();await pg.waitForTimeout(400);
 if(process.env.DOTS_SCREENSHOTS) await pg.screenshot({path:path.join(process.env.DOTS_SCREENSHOTS,'dots-living-full.png')});
 await pg.locator('.cam-preset[data-yaw="3.14159"]').click();await pg.waitForTimeout(700);
 console.log('BACK',await snap());assert.ok(Math.abs((await snap()).yaw)>3);
 if(process.env.DOTS_SCREENSHOTS) await pg.screenshot({path:path.join(process.env.DOTS_SCREENSHOTS,'dots-living-back.png')});
 await pg.locator('#resetCamBtn').click();await pg.locator('[data-tab="tab-think"]').click();
 await pg.locator('#btnSpeak').click();await pg.waitForTimeout(200);assert.equal((await snap()).speaking,true);
 await pg.locator('#estopBtn').click();await pg.waitForTimeout(500);
 assert.ok((await snap()).stopped);assert.equal((await snap()).morphs.jawOpen,0);
 assert.equal((await snap()).elbow,0);
 assert.equal((await snap()).listening,false);assert.equal((await snap()).speaking,false);
 await pg.evaluate(()=>window.__testVoice.utterance.onstart?.());
 assert.equal((await snap()).speaking,false);
 await pg.locator('#btnOpenMouth').click();await pg.waitForTimeout(500);assert.equal((await snap()).morphs.jawOpen,0);
 console.log('STOP',await snap());
 await pg.locator('#estopBtn').click();await pg.waitForTimeout(800);
 assert.equal((await snap()).stopped,false);
 await pg.locator('[data-tab="tab-style"]').click();
 await pg.locator('#btnToggleCanvas').click();assert.equal((await snap()).active,false);
 assert.match(await pg.locator('#rigMode').innerText(),/không phải 3D/);
 await pg.locator('#btnLiving').click();
 await pg.waitForFunction(()=>window.__DOTS_RIG_SNAPSHOT?.().active,{timeout:20000});
 await pg.setViewportSize({width:390,height:844});
 await pg.waitForTimeout(1000);
 if(process.env.DOTS_SCREENSHOTS) await pg.screenshot({path:path.join(process.env.DOTS_SCREENSHOTS,'dots-living-mobile.png')});
 const w=await pg.evaluate(()=>({vw:innerWidth,scroll:document.documentElement.scrollWidth,rect:document.querySelector('#stagePane').getBoundingClientRect().toJSON()}));
 console.log('MOBILE',w);assert.equal(w.vw,w.scroll);assert.ok(w.rect.width<390);assert.ok(w.rect.height>200);
 // Exercise a strictly display-only optional policy; oversized values must
 // not widen local defaults and smaller values must physically limit motion.
 await pg.route('**/api/body/policy',route=>route.fulfill({status:200,contentType:'application/json',body:JSON.stringify({
   ok:true,authority:'display_only',calibration:'engineering_simulation_not_biology',policy_digest:'a'.repeat(64),
   limits:{head_yaw_limit:5,head_pitch_limit:999,head_speed_limit:999,shoulder_limit:10,elbow_limit:10,
           limb_speed_limit:999,blink_limit:1,jaw_limit:.4,breathing_limit:.004,frame_step_limit:.1}
 })}));
 await pg.reload({waitUntil:'domcontentloaded'});
 await pg.waitForFunction(()=>window.__DOTS_RIG_SNAPSHOT?.().active && /DCL/.test(window.__DOTS_RIG_SNAPSHOT().policyLabel),{timeout:20000});
 const caps=(await snap()).motorLimits;
 assert.equal(caps.head_yaw_limit,5);assert.equal(caps.head_pitch_limit,13);
 assert.equal(caps.limb_speed_limit,100);assert.equal(caps.jaw_limit,.4);
 await pg.locator('#btnWave').click();await pg.waitForTimeout(900);
 assert.ok((await snap()).elbow <= .175);assert.ok((await snap()).shoulder <= .175);
 await pg.locator('#btnOpenMouth').click();await pg.waitForTimeout(600);assert.ok((await snap()).morphs.jawOpen<=.4);
 console.log('POLICY',await snap());
 console.log('PAGE ERRORS',errors);assert.equal(errors.length,0);
 await browser.close();console.log('PASS');
})().catch(e=>{console.error(e);process.exit(1)});
