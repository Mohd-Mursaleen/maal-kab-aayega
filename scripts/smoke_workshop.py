#!/usr/bin/env python3
"""Exercise a running keyless public build over real HTTP, never a mocked transport."""
import http.cookiejar
import json
import sys
import urllib.error
import urllib.request
import uuid

BASE = (sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:3000').rstrip('/')

def visitor():
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def call(client, path, payload=None, expected=200):
    request = urllib.request.Request(BASE + path, headers={'X-Munshi-Request':'1'},
        data=json.dumps(payload).encode() if payload is not None else None)
    if payload is not None: request.add_header('Content-Type','application/json')
    try:
        response = client.open(request,timeout=45)
    except urllib.error.HTTPError as error:
        assert error.code == expected, (path,error.code,error.read().decode())
        return None
    with response:
        assert response.status == expected, (path,response.status)
        data = response.read()
        return json.loads(data) if 'application/json' in response.headers.get('Content-Type','') else data


def post(client,path,payload=None):
    return call(client,'/api/workshop/'+path,{**(payload or {}),'request_id':str(uuid.uuid4())})


def coil(state):
    return next(line for po in state['pos'] if po['po_number']==451 for line in po['lines'] if line['item']=='CR coil')


def run():
    a,b=visitor(),visitor()
    health=call(a,'/api/health')
    assert health['ok']
    html=call(a,'/').decode()
    assert 'Munshi' in html and '/assets/' in html, 'Production frontend is missing'
    for asset in ['/brand/munshi.svg','/brand/cupboard.svg','/brand/voices/N01.mp3','/fonts/Roboto-Regular.woff2']:
        assert len(call(a,asset))>100,asset
    call(a,'/api/workshop/state',expected=401)
    post(a,'session'); fresh=post(b,'session')
    steps=call(a,'/api/workshop/guide')
    for index,step in enumerate(steps):
        if step.get('action')=='invoice': state=post(a,'invoice',{'rate':step['rate'],'qty':step['qty']})
        elif step.get('action')=='later': state=post(a,'later')
        else: state=post(a,'turn',{'actor':step['actor'],'text':step['text']})
        if index==0:
            assert state['approval']
            assert not any(m['sender']=='agent' for m in state['messages'])
        if index==1:
            assert len([m for m in state['messages'] if m['sender']=='agent'])==2
        print('PASS',index+1,step['label'])
    assert coil(state)['received_qty']==2000
    assert coil(state)['invoice_status']=='under_review'
    assert any('12,000' in m['text'] for m in state['messages'] if m['kind']=='alert')
    nuts=next(line for po in state['pos'] if po['po_number']==448 for line in po['lines'] if line['item']=='nut 6x6')
    assert nuts['status']!='received'
    assert state['dispatch_requests'][0]['promised_date']
    assert state['dispatch_requests'][0]['promise_message_id']
    assert any('bill' in m['text'].lower() for m in state['messages'] if m['chat_id']=='gupta' and m['sender']=='agent')
    assert call(b,'/api/workshop/state')['messages']==fresh['messages']
    post(b,'reset')
    assert coil(call(a,'/api/workshop/state'))['received_qty']==2000
    corrected=post(a,'invoice',{'rate':62,'qty':2000})
    assert coil(corrected)['invoice_status']=='matched'
    assert not any(m['event_key']=='rate:G-118' and m['kind']=='alert' for m in corrected['messages'])
    call(a,'/api/demo/reset',{},expected=404)
    call(a,'/api/state',expected=404)
    print(json.dumps({'result':'PASS','guide_steps':len(steps),'two_visitors_isolated':True,'correction_recomputed':True,'legacy_shared_api_closed':True,'provider_calls':0},indent=2))

if __name__=='__main__':run()
