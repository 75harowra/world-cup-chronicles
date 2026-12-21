import unittest
from unittest.mock import patch
import video_assistant as v

class SafetyTests(unittest.TestCase):
    def test_duplicate_episode(self):
        with self.assertRaises(RuntimeError): v.select_episode('1966')
    def test_duplicate_short(self):
        with self.assertRaises(RuntimeError): v.select_short('16-stadiums')
    def test_explicit_cinematic_remake(self):
        key, story = v.select_short(v.REMAKE_ID)
        self.assertEqual(key,v.REMAKE_ID)
        self.assertTrue(all(x['context_only'] and x['accent'] for x in story['scenes']))
        with patch.object(v.p,'read',return_value={'previous_short_previews':list(v.SHORTS)}):
            with self.assertRaises(RuntimeError):v.select_short(v.REMAKE_ID)
        self.assertNotEqual(v.select_short('auto')[0],v.REMAKE_ID)
    def test_title_match(self):
        self.assertTrue(v.match_title('Estadio Azteca.webm',['azteca']))
        self.assertFalse(v.match_title('Stadium concert.webm',['azteca']))
        self.assertFalse(v.match_title('Mexico 1986 football.webm',['mexico'],1970))
    def test_no_image_fallback(self):
        with patch.object(v.p,'request',return_value={'query':{'search':[]}}):
            with self.assertRaisesRegex(RuntimeError,'no still image fallback'):
                v.find_video({'heading':'stadium','queries':['test'],'anchors':['stadium']},None,5,set(),set())
    def test_preview_history_not_upload_history(self):
        self.assertNotEqual(v.select_episode('auto')['year'],1966)

if __name__=='__main__': unittest.main()

