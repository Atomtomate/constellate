const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();
for(const [n,o,nm,tx] of [['pages','http://localhost:8102','[name=name]','[name=text]'],['react','http://localhost:8103','label:has-text("Name") input','textarea >> nth=0']]){
 for(const how of ['offline','signed out','back by mistake']){
 const c=await b.newContext({viewport:{width:390,height:844}});const p=await c.newPage();p.setDefaultTimeout(3000);
 await p.goto(o+'/add');await p.fill('#password','pw');await p.click('button');await p.waitForSelector('text=Add to your');
 await p.fill(nm,'Test '+n+how);await p.fill(tx,'A long review');await p.click('.chip:has-text("Band")');
 if(how=='offline')await c.setOffline(true);if(how=='signed out')await c.clearCookies();
 let r='';
 if(how=='back by mistake'){await p.click('nav >> text=Collection');await p.waitForTimeout(400);await p.goBack();await p.waitForTimeout(500);r=await p.inputValue(tx).catch(()=>'no form')}
 else{await p.click('button:has-text("Save")').catch(e=>r='click:'+e.message.slice(0,60));await p.waitForTimeout(600);
  const still=await p.inputValue(tx,{timeout:500}).catch(()=>null);
  if(still!==null)r='still on screen: '+still;
  else{r='screen: '+p.url().slice(0,60);await c.setOffline(false);
   if(how=='signed out'){await p.fill('#password','pw').catch(()=>{});await p.click('button').catch(()=>{});await p.waitForTimeout(600);r+=' | after sign-in: '+await p.inputValue(tx,{timeout:500}).catch(()=>'no form')}
   await p.goBack().catch(()=>{});await p.waitForTimeout(500);r+=' | after going back: '+await p.inputValue(tx,{timeout:500}).catch(()=>'no form '+p.url())}}
 console.log(n,'|',how,'|',r);await c.close()}}
await b.close()})()
