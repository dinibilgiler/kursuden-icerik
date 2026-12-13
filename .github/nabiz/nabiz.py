#!/usr/bin/env python3
"""Birlikte nabzı: kandil başlangıç bildirimi, halka hedef bildirimleri (%50, %90, %100) ve Cuma Kehf halkası.
Her 15 dakikada bir GitHub Actions ile çalışır; bildirim.txt ve nabiz.json dosyalarını günceller."""
import json, os, time, datetime, urllib.request, urllib.error

KEY = 'AIzaSyAHXSGeA92CQUmEkfnDm_sgOLH6Pl0vKSg'  # uygulamanın herkese açık Firebase web anahtarı
FS = 'https://firestore.googleapis.com/v1/projects/kursuden-29670/databases/(default)/documents/'
TR = datetime.timezone(datetime.timedelta(hours=3))
NOW = int(time.time() * 1000)
SAAT = 3600 * 1000


def istek(url, veri=None, yontem=None, tok=None):
    h = {'Content-Type': 'application/json'}
    if tok: h['Authorization'] = 'Bearer ' + tok
    r = urllib.request.Request(url, data=json.dumps(veri).encode() if veri is not None else None, headers=h, method=yontem)
    try:
        with urllib.request.urlopen(r, timeout=20) as y: return json.loads(y.read() or b'{}')
    except urllib.error.HTTPError as e:
        if e.code == 404: return None
        raise


def oku(ad, vars_):
    try: return json.load(open(ad, encoding='utf-8'))
    except Exception: return vars_


def sayi(d, k):
    try: return int(d['fields'][k]['integerValue'])
    except Exception: return 0


def metin(d, k):
    try: return d['fields'][k]['stringValue']
    except Exception: return ''


def temiz(s): return ' '.join(str(s).replace('|', ' ').split())[:170]


def main():
    tok = istek('https://identitytoolkit.googleapis.com/v1/accounts:signUp?key=' + KEY, {'returnSecureToken': True}, 'POST')
    T, UID = tok['idToken'], tok['localId']
    etk, ortak, dur = oku('etkinlik.json', {}), oku('ortak.json', {'g': []}), oku('nabiz.json', {})
    satirlar = [l for l in open('bildirim.txt', encoding='utf-8').read().split('\n') if l.strip()] if os.path.exists('bildirim.txt') else []
    yeni = []

    def bildir(i, bas, bit, baslik, yazi, sayfa):
        if any(l.split('|')[0] == i for l in satirlar): return
        yeni.append('|'.join([i, 'birlikte', str(int(bas)), str(int(bit)), temiz(baslik), temiz(yazi), sayfa]))

    # 1) Kandil / canlı etkinlik başlangıcı
    c = etk.get('canli') or {}
    if c.get('id') and c.get('t') in ('h', 'k', 'd'):
        bas = int(datetime.datetime.fromisoformat(c['bas'].replace('Z', '+00:00')).timestamp() * 1000) if c.get('bas') else 0
        bit = int(datetime.datetime.fromisoformat(c['bit'].replace('Z', '+00:00')).timestamp() * 1000) if c.get('bit') else 0
        if bas and NOW < bas + 6 * SAAT and bas - NOW < 48 * SAAT:
            bildir('cl-%s-%d' % (c['id'], bas // 60000), bas, min(bit or bas + 8 * SAAT, bas + 8 * SAAT),
                   '🌙 ' + c.get('baslik', 'Birlikte zikir') + ' başladı',
                   'Şu an canlı: herkes birlikte zikrediyor. Siz de katılın, sayacı birlikte büyütelim.',
                   'cevrimici.html#%s-%s' % (c['t'], c['id']))

    # 2) Halka hedef bildirimleri
    ids = []
    if c.get('t') == 'k' and c.get('id'): ids.append((c['id'], c.get('baslik')))
    for g in ortak.get('g', []):
        if g.get('t') == 'k' and g.get('id') and g['id'] not in [x[0] for x in ids]: ids.append((g['id'], g.get('ad')))
    hd = dur.setdefault('hedef', {})
    for hid, ad in ids[:12]:
        d = istek(FS + 'halka/' + hid, tok=T)
        if not d: continue
        say, hedef = sayi(d, 'say'), max(1, sayi(d, 'hedef'))
        ad = metin(d, 'ad') or ad or 'Zikir halkası'
        oran = say * 100 // hedef
        gec = max([e for e in (50, 90, 100) if oran >= e] or [0])
        if hid not in hd: hd[hid] = gec; continue  # ilk görüşte eskiler için bildirim yok
        if gec > hd[hid]:
            hd[hid] = gec
            if gec == 100:
                b, y = '🤲 Hedefe ulaştık: ' + ad, '%s salavat/zikir tamamlandı. Katılan herkesten Allah razı olsun.' % format(hedef, ',').replace(',', '.')
            else:
                b, y = '📿 %s yüzde %d oldu' % (ad, gec), 'Şu an %s / %s. Hedefe az kaldı, siz de katılın.' % (format(say, ',').replace(',', '.'), format(hedef, ',').replace(',', '.'))
            bildir('hd-%s-%d' % (hid, gec), NOW, NOW + 12 * SAAT, b, y, 'cevrimici.html#k-' + hid)

    # 3) Cuma Kehf halkası (Perşembe 15:00'ten itibaren hazırlanır)
    t = datetime.datetime.now(TR)
    if t.weekday() == 4 or (t.weekday() == 3 and t.hour >= 15):
        cuma = (t + datetime.timedelta(days=1 if t.weekday() == 3 else 0)).date()
        kid = 'kehf%04d' % ((cuma - datetime.date(1970, 1, 1)).days // 7 % 10000)
        if not istek(FS + 'halka/' + kid, tok=T):
            f = {'ad': {'stringValue': 'Cuma Kehf halkası'}, 'zikir': {'stringValue': 'kehf'}, 'metin': {'stringValue': 'Kehf Sûresi'},
                 'hedef': {'integerValue': '1000'}, 'say': {'integerValue': '0'}, 'kur': {'stringValue': UID},
                 'kurAd': {'stringValue': 'Kürsüden Gönüllere'}, 'olus': {'integerValue': str(NOW)}, 'son': {'integerValue': str(NOW)}}
            istek(FS + 'halka?documentId=' + kid, {'fields': f}, 'POST', T)
            print('Kehf halkası açıldı:', kid)
        s9 = int(datetime.datetime(cuma.year, cuma.month, cuma.day, 9, 30, tzinfo=TR).timestamp() * 1000)
        bildir('kh-' + kid, s9, s9 + 12 * SAAT, '📖 Cuma Kehf halkası', 'Bugün Cuma: Kehf Sûresini birlikte okuyalım. Okuyunca halkada dokunun, kaç kişi okuduk görelim.', 'cevrimici.html#k-' + kid)

    # dosyaları yaz
    satirlar = [l for l in satirlar if len(l.split('|')) >= 7 and int(l.split('|')[3]) > NOW] + yeni
    satirlar.sort(key=lambda l: int(l.split('|')[2]))
    if yeni:
        open('bildirim.txt', 'w', encoding='utf-8').write('\n'.join(satirlar) + '\n')
        print('Yeni bildirim:', len(yeni))
    json.dump(dur, open('nabiz.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
