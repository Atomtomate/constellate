const {chromium}=require('playwright');(async()=>{
const b=await chromium.launch();const c=await b.newContext({viewport:{width:390,height:844},hasTouch:true,isMobile:true});const p=await c.newPage();p.setDefaultTimeout(3000);
p.on('pageerror',e=>console.log('ERR',e.message));
const o='http://localhost:8103';let n=0;const shot=async()=>{await p.waitForTimeout(250);await p.screenshot({path:`/tmp/t/r${++n}.png`,fullPage:true})};
await p.goto(o+'/add?text='+encodeURIComponent('https://youtube.com/@q2-lane?si=abc'));
await p.fill('#password','pw');await p.click('button');await p.waitForSelector('text=Add to your');
await p.fill('label:has-text("Name") input','Q2');await p.fill('textarea','A lane.');await p.click('summary');
await p.click('.chip:has-text("Band")');console.log('song visible',await p.locator('label:has-text("Song to start")').isVisible());
await p.click('.chip:has-text("Channel")');await p.click('[aria-label="4 stars"]');await p.click('.chip:has-text("old machines")');await p.fill('[aria-label="A new theme"]','quiet');await shot();
await p.click('button:has-text("Save")');await p.waitForURL('**/entry/*');await shot();const u=p.url();
await p.click('nav >> text=Kinds');await p.click('summary:has-text("Channel")');await p.click('li:has([value="How good"]) >> text=Take away');await p.waitForSelector('text=taken away');await shot();
await p.goto(u);await p.waitForSelector('text=No longer asked for');console.log('leftover ok');
await p.goto(o+'/kinds');await p.click('summary:has-text("Channel")');await p.click('text=Put back');await p.waitForSelector('text=taken away',{state:'detached'});await p.goto(u);await p.waitForSelector('dd');console.log('back',await p.locator('dl').first().innerText());
await p.goto(o+'/');await p.fill('[type=search]','lane');await p.waitForTimeout(300);console.log('live search',await p.locator('main li').count());
await p.goto(o+'/add?text=https://youtube.com/@q2-lane');await p.waitForURL(u);console.log('again ok');await b.close()})()
