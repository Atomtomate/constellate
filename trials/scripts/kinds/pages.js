const {chromium}=require('playwright');(async()=>{
const b=await chromium.launch();const c=await b.newContext({viewport:{width:390,height:844},hasTouch:true,isMobile:true,javaScriptEnabled:true});const p=await c.newPage();p.setDefaultTimeout(3000);
const o='http://localhost:8102';let n=0;const shot=async()=>p.screenshot({path:`/tmp/t/p${++n}.png`,fullPage:true});
await p.goto(o+'/add?text='+encodeURIComponent('https://youtube.com/@pell-two?si=abc'));
await p.fill('#password','pw');await p.click('button');await shot();
await p.fill('[name=name]','Pell Street');await p.fill('[name=text]','Chairs get a second life.');await p.click('summary');
await p.click('.chip:has-text("Band")');console.log('song visible',await p.locator('label:has-text("Song to start")').isVisible());
await p.click('.chip:has-text("Channel")');console.log('kept',await p.inputValue('[name=name]'));
await p.click('label:has(> [aria-label="4 stars"])');await p.click('.chip:has-text("old machines")');await p.fill('[name=new]','patient work, chairs');await shot();
await p.click('button:has-text("Save")');console.log(p.url());await shot();const u=p.url();
await p.goto(o+'/ask');await p.click('summary:has-text("Channel")');await shot();
await p.click('li:has([value="How good"]) >> text=Take away');await p.goto(u);await shot();
console.log('leftover',await p.locator('text=No longer asked for').isVisible());
await p.goto(o+'/ask');await p.click('summary:has-text("Channel")');await p.fill('[value="How good"]','How good');await p.locator('li').filter({has:p.locator('[value="How good"]')}).locator('button:has-text("Rename")').click();
await p.click('summary:has-text("Channel")');await p.click('li:has([value="How good"]) >> text=Put back');await p.goto(u);
console.log('back',await p.locator('dl').first().innerText());
await p.goto(o+'/?text=ägypten');console.log('search folded', await p.locator('li').count());await p.goto(o+'/?text=Ägypten');console.log('search exact', await p.locator('li').count());
await p.goto(o+'/');await shot();
await p.goto(o+'/add?text=https://youtube.com/@pell-two');console.log('again',p.url());
for(const x of ['/','/ask','/add'])
 {await p.goto(o+x);console.log(x)}
await b.close();
})()
