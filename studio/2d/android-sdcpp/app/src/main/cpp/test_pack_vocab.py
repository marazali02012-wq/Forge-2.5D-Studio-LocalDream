import unittest
from pack_vocab import decode_array

class VocabTest(unittest.TestCase):
    def test_preserves_zero_high_bytes_and_exact_count(self):
        name, raw = decode_array(b'static const unsigned char hello[] = {\r\n0x00, 0x80, 0xff,\r\n};\r\n')
        self.assertEqual((name, raw), ('hello', bytes([0, 128, 255])))

    def test_bad_input_fails_closed(self):
        for value in (b'gel', b'static const unsigned char hello[] = {0x1,};', b'static const unsigned char hello[] = {0xff, ++0x02,};'):
            with self.assertRaises(ValueError):
                decode_array(value)
if __name__ == '__main__':
    unittest.main()
