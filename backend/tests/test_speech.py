"""Offline speech contracts: exact pronunciation, complete vocabulary, safe caches."""

import ast
import contextlib
import hashlib
import io
import re
from pathlib import Path

import pytest

from app import db, handlers, samples, tts
from app.speech import number_words, to_speech, to_speech_roman
from scripts.prebuild_tts import collect_demo_texts


NUMBER_CASES = [
    (0, 'shunya', 'शून्य'), (1, 'ek', 'एक'), (7, 'saat', 'सात'),
    (10, 'das', 'दस'), (11, 'gyaarah', 'ग्यारह'), (19, 'unnees', 'उन्नीस'),
    (20, 'bees', 'बीस'), (21, 'ikkees', 'इक्कीस'), (29, 'untees', 'उनतीस'),
    (48, 'adtaalees', 'अड़तालीस'), (86, 'chhiyaasi', 'छियासी'), (99, 'ninyaanve', 'निन्यानवे'),
    (100, 'ek sau', 'एक सौ'), (101, 'ek sau ek', 'एक सौ एक'),
    (123, 'ek sau teis', 'एक सौ तेईस'), (448, 'chaar sau adtaalees', 'चार सौ अड़तालीस'),
    (451, 'chaar sau ikyaavan', 'चार सौ इक्यावन'), (615, 'chhe sau pandrah', 'छह सौ पंद्रह'),
    (686, 'chhe sau chhiyaasi', 'छह सौ छियासी'), (800, 'aath sau', 'आठ सौ'),
    (1000, 'ek hazaar', 'एक हज़ार'), (1100, 'gyaarah sau', 'ग्यारह सौ'),
    (1250, 'baarah sau pachaas', 'बारह सौ पचास'), (2000, 'do hazaar', 'दो हज़ार'),
    (4800, 'chaar hazaar aath sau', 'चार हज़ार आठ सौ'), (5000, 'paanch hazaar', 'पाँच हज़ार'),
    (15000, 'pandrah hazaar', 'पंद्रह हज़ार'),
    (125000, 'ek laakh pachchees hazaar', 'एक लाख पच्चीस हज़ार'),
    (2500000, 'pachchees laakh', 'पच्चीस लाख'),
    (9999999, 'ninyaanve laakh ninyaanve hazaar nau sau ninyaanve', 'निन्यानवे लाख निन्यानवे हज़ार नौ सौ निन्यानवे'),
]


@pytest.mark.parametrize('n,roman,dev', NUMBER_CASES)
@pytest.mark.parametrize('script', ['dev', 'roman'])
def test_number_words(n, roman, dev, script):
    assert number_words(n, script) == (dev if script == 'dev' else roman)


@pytest.mark.parametrize('n', [-1, 10000000, 1.5, True])
def test_number_words_range(n):
    with pytest.raises(ValueError):
        number_words(n)


def test_number_words_script():
    with pytest.raises(ValueError):
        number_words(1, 'latin')


SPEECH_CASES = [
    ('PO 448: 5000 nut kal subah, 2000 washer parso (due 28 se late). Sahi hai?',
     'पी ओ चार सौ अड़तालीस, पाँच हज़ार नट कल सुबह, दो हज़ार वॉशर परसों, ड्यू अट्ठाईस तारीख से लेट. सही है?'),
    ('Gaadi MH12 AB 4521 note kar li, bill shaam ko. Dhanyavaad.',
     'गाड़ी एम एच बारह, ए बी, पैंतालीस इक्कीस नोट कर ली, बिल शाम को. धन्यवाद.'),
    ('6x6 ke 5000 nut', 'छह बाई छह के पाँच हज़ार नट'),
    ('M12', 'एम बारह'),
    ('GJ05 AB 1234', 'जी जे पाँच, ए बी, बारह चौंतीस'),
    ('Sharma ka maal kab aayega?', 'शर्मा का माल कब आएगा?'),
    ('200 nut short hai, Sharma ko bata doon?', 'दो सौ नट शॉर्ट है, शर्मा को बता दूँ?'),
    ('Gupta Steel ka coil teen din late hai, Monday ko line 2 ruk sakti hai. Supplier ko call karun?',
     'गुप्ता स्टील का कॉइल तीन दिन लेट है, सोमवार को लाइन दो रुक सकती है. सप्लायर को कॉल करूँ?'),
    ('Kaunsa wala, 451 ya 452?', 'कौनसा वाला, चार सौ इक्यावन या चार सौ बावन?'),
    ('PO448 aur 456, 6 x 6, 6X6, M 12', 'पी ओ चार सौ अड़तालीस और चार सौ छप्पन, छह बाई छह, छह बाई छह, एम बारह'),
    ('5,000 nut, 1,25,000 washer, 2.5 ton, 1.5 ton, 2.75 ton',
     'पाँच हज़ार नट, एक लाख पच्चीस हज़ार वॉशर, ढाई टन, डेढ़ टन, दो दशमलव सात पाँच टन'),
    ('30 ko, 28 se, 31 tak, due 28, 11 baje', 'तीस तारीख को, अट्ठाईस तारीख से, इकतीस तारीख तक, ड्यू अट्ठाईस तारीख, ग्यारह बजे'),
    ('Monday Tuesday Wednesday Thursday Friday Saturday Sunday', 'सोमवार मंगलवार बुधवार गुरुवार शुक्रवार शनिवार रविवार'),
    ('MH12 AB 0005', 'एम एच बारह, ए बी, शून्य शून्य शून्य पाँच'),
]


@pytest.mark.parametrize('text,expected', SPEECH_CASES)
def test_to_speech(text, expected):
    assert to_speech(text) == expected
    assert to_speech(expected) == expected
    assert not re.search(r'[0-9A-Za-z]', expected)


@pytest.mark.parametrize('text,expected', [
    ('PO 448: 5000 nut kal subah, 2000 washer parso (due 28 se late). Sahi hai?',
     'pi o chaar sau adtaalees, paanch hazaar nut kal subah, do hazaar washer parso, due atthaais taareekh se late. Sahi hai?'),
    ('MH12 AB 4521, 6x6, M12, 30 ko, 11 baje, Monday',
     'em ech baarah, e bi, paintaalees ikkees, chhe by chhe, em baarah, tees taareekh ko, gyaarah baje, Monday'),
    ('GJ05 AB 0005', 'ji je paanch, e bi, shunya shunya shunya paanch'),
    ('2.5 ton aur 1.5 ton, 0.05 ton', 'dhai ton aur dedh ton, shunya dashamlav shunya paanch ton'),
])
def test_roman_context_pipeline(text, expected):
    assert to_speech_roman(text) == expected
    assert to_speech_roman(expected) == expected


def test_unknown_words_pass_through():
    assert to_speech('unlistedwidget 123?') == 'unlistedwidget एक सौ तेईस?'
    assert to_speech('nutmeg NUT nut') == 'nutmeg नट नट'


def test_all_replies_and_samples_have_complete_speech_vocabulary():
    with contextlib.redirect_stdout(io.StringIO()):
        texts = collect_demo_texts()
    texts += [sample['transcript'] for sample in samples.all_samples()]
    # No Latin pass-through allow-list: every bundled utterance is covered.
    leftovers = sorted({word.lower() for text in texts for word in re.findall(r'[A-Za-z]+', to_speech(text))})
    print('Leftover Latin words:', leftovers)
    assert leftovers == []
    for text in texts:
        spoken = to_speech(text)
        assert not re.search(r'[0-9]', spoken), text
        assert to_speech(spoken) == spoken, text


def test_literal_reply_vocabulary():
    tree = ast.parse((Path(__file__).parents[1] / 'app/handlers.py').read_text())
    texts = [node.value for node in ast.walk(tree)
             if isinstance(node, ast.Constant) and isinstance(node.value, str)
             and ' ' in node.value and re.search('[A-Za-z]', node.value)
             and not any(marker in node.value for marker in (
                 'Conversation state machine', 'SELECT', 'UPDATE', 'INSERT', 'WHERE', 'SET ', r'\b', '(?:', 'Unknown chat'))]
    leftovers = sorted({w.lower() for text in texts for w in re.findall('[A-Za-z]+', to_speech(text))})
    print('Literal reply leftover Latin words:', leftovers)
    assert leftovers == []


def test_cache_hashes_speech_speaker_and_version(tmp_path, monkeypatch):
    monkeypatch.setattr(tts, 'TTS_DIR', tmp_path)
    text = 'PO 448, 5000 nut'
    old = tmp_path / (hashlib.sha1((text + '|ritu').encode()).hexdigest() + '.mp3')
    old.write_bytes(b'stale digit-reading clip')
    expected = hashlib.sha1((to_speech(text) + '|ritu|v3-hindi-numbers').encode()).hexdigest() + '.mp3'
    assert tts.cache_path(text, 'ritu').name == expected
    assert tts.cache_path(text, 'ritu') != old
    assert tts.cache_path(text, 'ritu') == tts.cache_path(to_speech(text), 'ritu')
    assert tts.cache_path(text, 'ritu') != tts.cache_path(text, 'kabir')
    monkeypatch.setenv('TTS_DISABLED', '0')
    monkeypatch.setenv('EDGE_TTS_FALLBACK', '0')
    assert tts.speak_hindi(text) is None


def test_bot_speech_text_is_stored_and_returned(client):
    response = client.post('/api/chats/store/voice', data={'sample_id': '04_store_today'}).json()
    assert response['bot_messages'][0]['text'].startswith('Chaar item.')
    for message in response['bot_messages']:
        assert message['speech_text'] == to_speech(message['text'])
    stored = client.get('/api/chats/store/messages').json()
    message = next(m for m in stored if m['id'] == response['bot_messages'][0]['id'])
    assert message['speech_text'] == response['bot_messages'][0]['speech_text']
    assert message['text'] == response['bot_messages'][0]['text']


@pytest.mark.parametrize('count', [1, 4])
@pytest.mark.parametrize('english', [True, False])
def test_today_counts_listed_parts(client, count, english):
    with db.get_conn() as conn:
        conn.execute("UPDATE po_lines SET status='received'")
        conn.execute("UPDATE po_lines SET status='pending' WHERE id IN (SELECT id FROM po_lines ORDER BY id LIMIT ?)", (count,))
        conn.execute("UPDATE po_lines SET due_date=?", (db.today(conn),))
        text = handlers.answer_question(conn, {'intent': 'question_today', 'language': 'en' if english else 'hinglish'})
    expected = f'{count} {"item" if count == 1 else "items"}.' if english else ('Ek item.' if count == 1 else 'Chaar item.')
    assert text.startswith(expected)


def test_existing_database_migrates_without_changing_display_or_audio(client):
    with db.get_conn() as conn:
        message = db.message(conn, 'sharma', 'PO 448', audio_url='/old.mp3')
        conn.execute('ALTER TABLE messages DROP COLUMN speech_text')
    db.init_schema()
    with db.get_conn() as conn:
        migrated = db.one(conn, 'SELECT * FROM messages WHERE id=?', (message['id'],))
    assert migrated['text'] == 'PO 448'
    assert migrated['audio_url'] == '/old.mp3'
    assert migrated['speech_text'] == 'पी ओ चार सौ अड़तालीस'
