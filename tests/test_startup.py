import base64
from pathlib import Path
import sys
import unittest
from urllib.parse import urlencode

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from convert import ConversionError, convert
from startup import dmg_registers
from server import sample_rom
import test_converter

class StartupTests(unittest.TestCase):
    def test_documented_cpu_flags_and_supported_io(self):
        for checksum, flags in [(0,0x80),(1,0xB0),(255,0xB0)]:
            data=bytearray(sample_rom());data[0x14D]=checksum
            state=dmg_registers(data)
            self.assertEqual({k:state[k] for k in ['a','f','b','c','d','e','h','l','pc','sp']},
                             dict(a=1,f=flags,b=0,c=19,d=0,e=216,h=1,l=77,pc=256,sp=65534))
            self.assertEqual([state[k] for k in ['m65284','m65295','m65344','m65345','m65348','m65351','m65535']],
                             [171,225,145,133,0,252,0])
            self.assertEqual([state[k] for k in ['m65318','m65317','m65316','m65297','m65298','m65299','m65300','apu-length1','apu-shadow']], [129,243,119,128,243,193,7,64,1985])
            self.assertEqual([state[k] for k in ['div-low','lcd-line','lcd-dot']], [0,153,4])

    def test_invalid_or_raw_profile_is_rejected(self):
        for startup in ['bogus','dmg']:
            with self.assertRaises(ConversionError):convert(b'\x76','x.bin','raw',startup=startup)

    def test_online_profile_survives_reset_form_and_metadata(self):
        body=urlencode(dict(payload=base64.urlsafe_b64encode(sample_rom()).decode(),name='dmg.gb',
                            format='gb',mode='portable',display='registers',startup='dmg',delivery='open')).encode()
        response=test_converter.ServerTests.request(self,body)
        self.assertEqual(response['status'],'200 OK')
        self.assertIn(b'name="startup" value="dmg"',response['body'])
        self.assertIn(b'DMG register profile',response['body'])
        self.assertNotIn(b'PC starts at 0100; other CPU registers',response['body'])

    def test_existing_diagnostic_reset_stays_default(self):
        page=convert(sample_rom(),'old.gb',online=True)
        self.assertIn('name="startup" value="diagnostic"',page)
        self.assertIn('PC starts at 0100; other CPU registers',page)
