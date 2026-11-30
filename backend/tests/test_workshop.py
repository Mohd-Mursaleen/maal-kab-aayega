import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.workflow import GUIDE

HEADERS = {"X-Munshi-Request": "1"}


def start(client):
    response = client.post('/api/workshop/session', headers=HEADERS)
    assert response.status_code == 200, response.text
    return response.json()


def post(client, path, payload=None):
    payload = {**(payload or {}), 'request_id': str(uuid.uuid4())}
    response = client.post('/api/workshop/' + path, json=payload, headers=HEADERS)
    assert response.status_code == 200, response.text
    return response.json()


def say(client, text, actor='owner'):
    return post(client, 'turn', {'actor': actor, 'text': text})


def line(state, po=451, item='CR coil'):
    return next(l for p in state['pos'] if p['po_number'] == po for l in p['lines'] if l['item'] == item)


def agents(state):
    return [m for m in state['messages'] if m['sender'] == 'agent']


def guide(client):
    state = start(client)
    for step in GUIDE:
        if step.get('action') == 'later':
            state = post(client, 'later')
        elif step.get('action') == 'invoice':
            state = post(client, 'invoice', {'rate': step['rate'], 'qty': step['qty']})
        else:
            state = say(client, step['text'], step['actor'])
    return state


def test_full_story_and_recomputed_bill(client):
    state = guide(client)
    assert state['goal']['quantity'] == 5
    assert line(state)['received_qty'] == 2000
    assert line(state)['status'] == 'received'
    assert line(state)['invoice_status'] == 'under_review'
    assert any('12,000' in m['text'] for m in state['messages'] if m['kind'] == 'alert')
    assert state['dispatch_requests'][0]['promised_date'] == '2026-11-27'
    assert line(state,448,'nut 6x6')['status'] != 'received'
    assert any('bill' in m['text'].lower() for m in agents(state) if m['chat_id'] == 'gupta')
    corrected = post(client, 'invoice', {'rate':62,'qty':2000})
    assert line(corrected)['invoice_status'] == 'matched'
    assert not any(m['kind']=='alert' and m['event_key']=='rate:G-118' for m in corrected['messages'])
    assert any(m['kind']=='alert' and m['event_key'].startswith('delay:') for m in corrected['messages'])


@pytest.mark.parametrize('answer',['no','नहीं','cancel','नहीं मत पूछो'])
def test_declining_never_contacts_suppliers(client, answer):
    start(client)
    proposed = say(client,'कल पाँच अलमारियाँ बनवानी हैं।')
    assert proposed['approval']
    assert not agents(proposed)
    state = say(client,answer)
    assert not state['approval'] and not agents(state)
    assert not agents(say(client,'हाँ, पूछो।'))


@pytest.mark.parametrize('text',['हाँ, पूछो।','yes but do not ask','ask unknown supplier about coils','कल पचास अलमारियाँ बनवानी हैं।'])
def test_no_permission_from_unrelated_or_ambiguous_text(client,text):
    start(client)
    assert not agents(say(client,text))


def test_question_cancels_stale_permission(client):
    start(client)
    say(client,'कल पाँच अलमारियाँ बनवानी हैं।')
    say(client,'aaj kaunsa maal aana hai?')
    assert not agents(say(client,'हाँ, पूछो।'))
    say(client,'कल पाँच अलमारियाँ बनवानी हैं।')
    say(client,'five cupboards next week')
    assert not agents(say(client,'हाँ, पूछो।'))


def test_two_clients_and_reset_are_isolated(client):
    start(client)
    say(client,'कल पाँच अलमारियाँ बनवानी हैं।')
    with TestClient(app) as other:
        fresh = start(other)
        assert fresh['goal'] is None
        other.post('/api/workshop/reset',headers=HEADERS)
        state=client.get('/api/workshop/state').json()
        assert state['goal']['quantity']==5
        other.cookies.set('munshi_workshop','../../test')
        assert other.get('/api/workshop/state').status_code==401


def test_replay_idempotency_and_id_conflict(client):
    start(client)
    say(client,'कल पाँच अलमारियाँ बनवानी हैं।')
    body={'actor':'owner','text':'हाँ, पूछो।','request_id':'one-approval-request'}
    first=client.post('/api/workshop/turn',json=body,headers=HEADERS).json()
    second=client.post('/api/workshop/turn',json=body,headers=HEADERS).json()
    assert len(agents(first))==len(agents(second))==2
    assert second['replayed']
    body['text']='no'
    assert client.post('/api/workshop/turn',json=body,headers=HEADERS).status_code==409


def test_public_boundary_csrf_and_voice_disabled(client, monkeypatch):
    monkeypatch.setenv('MUNSHI_PUBLIC','1')
    assert client.post('/api/workshop/session').status_code==403
    start(client)
    assert client.post('/api/demo/reset').status_code==404
    assert client.get('/api/state').status_code==404
    assert client.post('/api/workshop/reset',headers={**HEADERS,'Origin':'https://evil.example'}).status_code==403
    assert client.get('/api/workshop/state').headers['cache-control']=='no-store'
    response=client.post('/api/workshop/voice',files={'audio':('a.webm',b'audio','audio/webm')},headers=HEADERS)
    assert response.status_code==503


def test_supplier_reply_before_approved_enquiry_is_blocked(client):
    start(client)
    response=client.post('/api/workshop/turn',json={'actor':'gupta','text':'coil kal bhejunga','request_id':'unapproved-reply'},headers=HEADERS)
    assert response.status_code==409


def test_status_after_receipt_uses_displayed_coil_not_legacy_sheet(client):
    guide(client)
    state=say(client,'Gupta ki coil kab aayegi?')
    answer=state['messages'][-1]['text']
    assert '2000' in answer and 'received' in answer
    assert 'sheet' not in answer and '1000' not in answer


def test_nuts_dispatch_promise_does_not_become_arrival_answer(client):
    guide(client)
    state=say(client,'Vikram ke nuts kab aayenge?')
    answer=state['messages'][-1]['text']
    assert 'promise' in answer and 'receive hona abhi record nahi' in answer


def test_general_status_stays_in_the_configured_workshop(client):
    start(client)
    state=say(client,'aaj kaunsa maal aana hai?')
    answer=state['messages'][-1]['text']
    assert 'Coil' in answer and 'Nuts' in answer
    assert 'sheet' not in answer and 'washer' not in answer


def test_quantity_change_recomputes_alert(client):
    guide(client)
    state=say(client,'PO 451 की कॉइल आ गई। तोल में 1900 किलो है।','store')
    assert line(state)['received_qty']==1900
    rate=next(m for m in state['messages'] if m['event_key']=='rate:G-118')
    assert '11,400' in rate['text']
    assert any(m['event_key']=='supply:G-118' for m in state['messages'])


@pytest.mark.parametrize('rate,qty',[(0,2000),(float('inf'),2000),(62,-1)])
def test_bad_invoice_fields(client,rate,qty):
    start(client)
    # JSON-compliant invalids; non-finite values are also forbidden by the model.
    if rate==float('inf'):
        payload='{"rate": Infinity, "qty": 2000, "request_id": "invalid-invoice"}'
        response=client.post('/api/workshop/invoice',content=payload,headers={**HEADERS,'Content-Type':'application/json'})
    else:
        response=client.post('/api/workshop/invoice',json={'rate':rate,'qty':qty,'request_id':'invalid-invoice'},headers=HEADERS)
    assert response.status_code==400



def test_voice_only_returns_draft_and_never_mutates_workshop(client, monkeypatch):
    from app import stt
    monkeypatch.setenv('ALLOW_LIVE_STT','1')
    monkeypatch.setenv('GROQ_API_KEY','mock-key-never-sent')
    calls=[]
    def recognise(data, name, mime):
        calls.append((data,name,mime))
        return {'text':'कल पाँच अलमारियाँ बनवानी हैं।','confidence':.95,'source':'whisper'}
    monkeypatch.setattr(stt,'transcribe',recognise)
    before=start(client)
    response=client.post('/api/workshop/voice',files={'audio':('recording.webm',b'mock-audio','audio/webm')},headers=HEADERS)
    assert response.status_code==200, response.text
    assert response.json()['sent'] is False
    assert calls==[(b'mock-audio','recording.webm','audio/webm')]
    after=client.get('/api/workshop/state').json()
    assert after['messages']==before['messages'] and after['goal'] is None


def test_voice_global_limit_survives_visitor_reset(client, monkeypatch):
    from app import stt
    monkeypatch.setenv('ALLOW_LIVE_STT','1')
    monkeypatch.setenv('GROQ_API_KEY','mock-key-never-sent')
    monkeypatch.setenv('DAILY_VOICE_LIMIT','1')
    monkeypatch.setattr(stt,'transcribe',lambda *args:{'text':'test','confidence':.9,'source':'whisper'})
    start(client)
    kwargs={'files':{'audio':('a.wav',b'mock','audio/wav')},'headers':HEADERS}
    assert client.post('/api/workshop/voice',**kwargs).status_code==200
    post(client,'reset')
    assert client.post('/api/workshop/voice',**kwargs).status_code==429


@pytest.mark.parametrize('failure',['provider','no_speech','invalid_audio'])
def test_voice_failure_does_not_fabricate_or_send(client, monkeypatch, failure):
    from app import stt
    monkeypatch.setenv('ALLOW_LIVE_STT','1')
    monkeypatch.setenv('GROQ_API_KEY','mock-key-never-sent')
    def recognise(*args):
        if failure=='provider': raise RuntimeError('test timeout')
        if failure=='invalid_audio': raise stt.AudioError('Cannot read audio duration')
        return {'text':'','confidence':.1,'source':'whisper'}
    monkeypatch.setattr(stt,'transcribe',recognise)
    before=start(client)
    response=client.post('/api/workshop/voice',files={'audio':('a.wav',b'mock','audio/wav')},headers=HEADERS)
    assert response.status_code==(400 if failure=='invalid_audio' else 502)
    assert client.get('/api/workshop/state').json()['messages']==before['messages']


def test_oversize_recording_does_not_call_provider(client, monkeypatch):
    from app import stt
    monkeypatch.setenv('ALLOW_LIVE_STT','1')
    monkeypatch.setenv('GROQ_API_KEY','mock-key-never-sent')
    monkeypatch.setattr(stt,'transcribe',lambda *args:pytest.fail('must not call provider'))
    start(client)
    response=client.post('/api/workshop/voice',files={'audio':('a.wav',b'x'*(4*1024*1024+1),'audio/wav')},headers=HEADERS)
    assert response.status_code==413


def test_capacity_bounds_new_sessions_not_existing_visitor(client, monkeypatch):
    monkeypatch.setenv('MAX_DEMO_SESSIONS','1')
    start(client)
    with TestClient(app) as other:
        assert other.post('/api/workshop/session',headers=HEADERS).status_code==503
    assert client.post('/api/workshop/session',headers=HEADERS).status_code==200


def test_dispatch_does_not_make_up_an_arrival(client):
    c=client; start(c); say(c, GUIDE[0]['text']); say(c, 'हाँ पूछो')
    s=say(c, 'PO 451 की कॉइल कल भेजूँगा। आज नहीं आएगी।', 'gupta')
    line=next(p['lines'][0] for p in s['pos'] if p['po_number']==451)
    assert line['dispatch_date']=='2026-11-28'
    assert line['arrival_date'] is None and not line['arrival_reported']
    s=say(c, 'Gupta ki coil kab aayegi?')
    assert 'Pahunchne ka confirmation nahi hai' in s['messages'][-1]['text']
    assert '2026-11-29' not in s['messages'][-1]['text']


def test_quantity_only_mismatch_can_request_a_corrected_bill(client):
    c=client; start(c); say(c, GUIDE[0]['text']); say(c, 'हाँ पूछो')
    say(c, GUIDE[8]['text'].replace('2000', '1900'), 'store')
    s=c.post('/api/workshop/invoice',headers=HEADERS,json={'request_id':str(uuid.uuid4()),'rate':62,'qty':2000}).json()
    assert any(m['event_key']=='supply:G-118' and '100' in m['text'] and m['kind']=='alert' for m in s['messages'])
    s=say(c, GUIDE[10]['text'])
    assert s['approval']['intent']=='request_revised_bill'
    s=say(c, 'हाँ पूछो')
    texts=[m['text'] for m in s['messages'] if m['chat_id']=='gupta' and m['sender']=='agent']
    assert any('1900' in t and '2000' in t and 'Quantity' in t for t in texts)


def test_oversized_upload_is_rejected_before_multipart_parse(client, monkeypatch):
    from starlette.formparsers import MultiPartParser
    async def forbidden(*args,**kwargs):
        raise AssertionError('Oversized multipart must not reach the parser')
    monkeypatch.setattr(MultiPartParser,'parse',forbidden)
    c=client; start(c)
    response=c.post('/api/workshop/voice',headers={**HEADERS,'Content-Length':'5000000'},files={'audio':('x.webm',b'small','audio/webm')})
    assert response.status_code==413


def test_chunked_body_is_bounded_before_downstream():
    import asyncio
    from app.bodylimit import BodyLimitMiddleware
    messages=[]
    async def downstream(*args):
        raise AssertionError('Oversized request must not reach application')
    chunks=iter([{'type':'http.request','body':b'x'*10000,'more_body':True}, {'type':'http.request','body':b'x'*10000,'more_body':False}])
    async def receive(): return next(chunks)
    async def send(message): messages.append(message)
    scope={'type':'http','path':'/api/workshop/turn','method':'POST','headers':[]}
    asyncio.run(BodyLimitMiddleware(downstream)(scope,receive,send))
    assert messages[0]['status']==413


def test_configured_demo_day_is_used_for_the_new_workshop(client, monkeypatch):
    monkeypatch.setenv('DEMO_TODAY','2030-05-10')
    state=start(client)
    assert state['demo_today']=='2030-05-10'
    state=say(client,GUIDE[0]['text'])
    assert state['goal']['needed_date']=='2030-05-11'
    state=post(client,'later')
    assert state['demo_today']=='2030-05-12'
