import json,re,urllib.request,http.cookiejar,sys
o=sys.argv[1]
j=http.cookiejar.CookieJar();op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(j))
op.open(o+'/sign-in',b'password=pw')
def call(m,p,b=None):
    r=op.open(urllib.request.Request(o+p,json.dumps(b).encode() if b is not None else None,{'content-type':'application/json'},method=m)).read()
    return json.loads(r) if r else None
K={}
for n,ds in {'Channel':[('Start with','words'),('Good for','words'),('My rating','stars')],'Band':[('Where they are from','words'),('Song to start with','words'),('Last seen live','date')],'Website':[('What I go there for','words')]}.items():
    k=call('POST','/kinds',{'name':n})
    for d,t in ds: call('POST',f"/kinds/{k['id']}/details",{'name':d,'type':t})
for k in call('GET','/kinds'): K[k['name']]={'id':k['id'],**{d['name']:d['id'] for d in k['details']}}
def e(kind,name,link,text,themes,**v):
    call('POST','/entries',{'kind_id':K[kind]['id'],'name':name,'links':['https://'+link],'text':text,'themes':themes,'details':{K[kind][a.replace('_',' ')]:b for a,b in v.items()}})
e('Band','Die Ärmelkanäle','open.spotify.com/artist/abc','Every song is a map sheet.',['maps and places'],Where_they_are_from='Ägypten',Last_seen_live='2026-06-13')
e('Channel','Mill & Marrow','youtube.com/@mill-and-marrow','Brings watermills back to work.',['old machines','patient work'],Start_with='The wheel that turned backwards',My_rating='5')
e('Website','Index of Small Machines','index.example','Drawings of machines.',['old machines'])
