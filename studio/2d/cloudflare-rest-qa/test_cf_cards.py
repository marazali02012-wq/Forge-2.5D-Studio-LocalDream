import base64, io, json, tempfile, unittest
from pathlib import Path
from PIL import Image
import cf_cards as q

def response(width=512,height=768,kind='PNG'):
    b=io.BytesIO()
    Image.new('RGB',(width,height),(125,31,17)).save(b,kind)
    return json.dumps({'success':True,'result':{'image':base64.b64encode(b.getvalue()).decode()}}).encode(),b.getvalue()

class Tests(unittest.TestCase):
    def test_preflight(self):
        for plan,left,key in [('paid',10000,'key'),('free',59,'key'),('free',600,''),('free',10001,'key')]:
            with self.assertRaises(q.Stop): q.preflight(key,'a'*32,plan,left,1,1)
        self.assertEqual(len(q.preflight('key','a'*32,'free',300,1,5)),5)
    def test_multipart(self):
        c,b=q.form(q.CARDS[0][1]); self.assertIn('multipart/form-data',c)
        self.assertIn(b'name="width"\r\n\r\n512\r\n',b); self.assertIn(b'name="height"\r\n\r\n768\r\n',b)
    def test_original_formats_and_size(self):
        for kind,suffix in [('PNG','.png'),('JPEG','.jpg')]:
            b,raw=response(kind=kind)
            self.assertEqual(q.decode(b),(raw,suffix))
        with self.assertRaises(q.Stop): q.decode(response(1024,1024)[0])
    def test_bad_payload_429_is_not_retried(self):
        with self.assertRaises(q.Stop): q.decode(b'{"success":false}')
        with tempfile.TemporaryDirectory() as d:
            calls=[]
            def rate(prompt):
                calls.append(prompt)
                raise q.Stop('429: dur')
            self.assertRaises(q.Stop,q.batch,Path(d)/'out',q.CARDS[:5],rate)
            self.assertEqual(len(calls),1)
    def test_resume_never_overwrites_or_regenerates(self):
        b,raw=response()
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'out'
            q.batch(root,q.CARDS[:1],lambda _:b)
            self.assertEqual((root/'01-koz-buyucusu.png').read_bytes(),raw)
            with self.assertRaises(q.Stop): q.batch(root,q.CARDS[:1],lambda _:self.fail('duplicate paid request'))
    def test_one_failure_stops_remaining_preserving_completed(self):
        b,raw=response()
        calls=[]
        def request(prompt):
            calls.append(prompt)
            return b if len(calls)==1 else response(1024,1024)[0]
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'out'
            with self.assertRaises(q.Stop): q.batch(out,q.CARDS[:5],request)
            self.assertEqual(len(calls),2)
            self.assertTrue((out/'01-koz-buyucusu.png').exists())
            self.assertFalse((out/'02-ayaz-muhafizi.png').exists())
if __name__=='__main__': unittest.main()
