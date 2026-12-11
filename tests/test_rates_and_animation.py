import re, unittest
from services.extension_patterns import ANIMATION_PATTERN, SELF_DESTRUCT_PATTERN
from services.rates import RatesConfig, build_snapshot, extract_path, format_snapshot, parse_number
from services.text_animation import MAX_FRAMES, build_frames

class RatesTests(unittest.TestCase):
    def test_persian_number(self): self.assertEqual(parse_number("۹۰٬۰۰۰"),90000)
    def test_invalid_numbers(self):
        for value in (True,0,-1,"abc",None,float("inf")):
            with self.assertRaises(ValueError): parse_number(value)
    def test_path(self): self.assertEqual(extract_path({"data":[{"p":7}]},"data.0.p"),7)
    def test_rial(self):
        cfg=RatesConfig(iran_url="https://example.test",usd_path="usd",iran_unit="rial")
        self.assertEqual(build_snapshot(cfg,None,{"usd":900000}).usd_toman,90000)
    def test_no_fake_iran_prices(self):
        cfg=RatesConfig(); text=format_snapshot(build_snapshot(cfg,{"price":2650},None),cfg)
        self.assertIn("2,650.00 دلار",text); self.assertIn("در دسترس نیست",text)
    def test_https_required(self):
        self.assertFalse(RatesConfig(iran_url="http://x",usd_path="a").iran_configured)
        self.assertTrue(RatesConfig(iran_url="https://x",usd_path="a").iran_configured)

class AnimationTests(unittest.TestCase):
    def test_plain_final_frame(self):
        for style in ("type","word","blink"):
            frames=build_frames("hello big world",style)
            self.assertEqual(frames[-1],"hello big world")
            self.assertTrue(all(a!=b for a,b in zip(frames,frames[1:])))
    def test_bounded_frames(self): self.assertLessEqual(len(build_frames("x"*200)),MAX_FRAMES)
    def test_invalid(self):
        for text,style in ((" ","type"),("x"*201,"type"),("hi","bad")):
            with self.assertRaises(ValueError): build_frames(text,style)

class PatternTests(unittest.TestCase):
    def test_animation(self):
        m=re.match(ANIMATION_PATTERN,".انیمیشن کلمه سلام دنیا")
        self.assertEqual((m.group(1),m.group(2)),("کلمه","سلام دنیا"))
    def test_self_destruct(self):
        m=re.match(SELF_DESTRUCT_PATTERN,".خودحذف 30s متن محرمانه")
        self.assertEqual((m.group(1),m.group(2)),("30s","متن محرمانه"))

if __name__=="__main__": unittest.main()
