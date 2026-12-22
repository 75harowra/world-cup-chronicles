import unittest
from unittest.mock import patch
import video_assistant as v

class SafetyTests(unittest.TestCase):
    def test_duplicate_episode(self):
        with self.assertRaises(RuntimeError): v.select_episode('1966')
    def test_duplicate_short_and_alias(self):
        for topic in ('16-stadiums','16-stadiums-cinematic-v2','48-to-1','39-days'):
            with self.assertRaises(RuntimeError): v.select_short(topic)
        self.assertEqual(v.idea_id('16-stadiums'),v.idea_id('16-stadiums-cinematic-v2'))
        self.assertEqual(v.idea_id('48-team-revolution'),v.idea_id('48-to-1'))
    def test_next_short_and_idea_not_repeated(self):
        with patch.object(v.p,'read',return_value={'previous_short_previews':[]}):
            key,story=v.select_short('auto')
        self.assertEqual(key,'1994-first-penalty-final')
        with patch.object(v.p,'read',return_value={'previous_short_previews':[],'previous_short_ideas':[story['idea']]}):
            self.assertNotEqual(v.select_short('auto')[0],key)
            with self.assertRaises(RuntimeError):v.select_short(key)
    def test_exhaustion_stops(self):
        with patch.object(v.p,'read',return_value={'previous_short_previews':list(v.SHORTS)}):
            with self.assertRaises(RuntimeError):v.select_short('auto')
    def test_pixabay_role_filter(self):
        self.assertTrue(v.pixabay_relevant('kick','soccer, kicking, ball'))
        self.assertTrue(v.pixabay_relevant('goal','football, goal, goalkeeper'))
        self.assertFalse(v.pixabay_relevant('goal','soccer, stadium, crowd'))
        self.assertFalse(v.pixabay_relevant('kick','american football, kick'))
        self.assertFalse(v.pixabay_relevant('goal','soccer, goal, animation'))
        with patch.dict(v.os.environ,{'PIXABAY_API_KEY':''}):
            self.assertIsNone(v.search_pixabay('goal',5,set(),set()))
    def test_title_match(self):
        self.assertTrue(v.match_title('Estadio Azteca.webm',['azteca']))
        self.assertFalse(v.match_title('Stadium concert.webm',['azteca']))
        self.assertFalse(v.match_title('Mexico 1986 football.webm',['mexico'],1970))
    def test_no_image_fallback(self):
        with patch.object(v.p,'request',return_value={'query':{'search':[]}}):
            with self.assertRaisesRegex(RuntimeError,'no still image fallback'):
                v.find_video({'heading':'stadium','queries':['test'],'anchors':['stadium']},None,5,set(),set())
    def test_next_episode_reviewed_plan(self):
        ep=next(x for x in v.p.read('episodes.json') if x['year']==1970)
        self.assertEqual(ep['year'],1970)
        scenes,sources=v.episode_scenes(ep)
        self.assertEqual(len(scenes),12)
        self.assertEqual(sum(len(s['visual_categories']) for s in scenes),24)
        self.assertTrue(all('fifa.com' in x for x in sources))
    def test_unrelated_or_repeated_visual_role_rejected(self):
        for roles in (['dog','match'],['goal','goal'],['stadium'],['random','fans']):
            with self.assertRaises(RuntimeError):
                v.validate_visual_plan([{'heading':'test','visual_categories':roles}])
    def test_duration_both_formats(self):
        for seconds,count in ((30,3),(240,12)):
            with patch.object(v.p,'SECONDS',seconds):
                pace,frames=v.p.speech_timing([(None,[],seconds/count-.85)]*count)
                self.assertEqual(sum(frames),seconds*30)
                self.assertTrue(.8<=pace<=1.22)
    def test_minimum_source_duration(self):
        self.assertAlmostEqual(v.minimum_source_seconds(10),8.35)
        self.assertGreater(v.minimum_source_seconds(10),8)
        self.assertLess(v.minimum_source_seconds(10),10)
    def test_verified_pool_roles(self):
        pool=v.p.read('assistant_assets.json')
        self.assertTrue({3192198,6078256,6078257}.issubset({row[0] for row in pool['kick']}))
        self.assertTrue({6084025,6077727,15436954}.issubset({row[0] for row in pool['goal']}))
    def test_all_new_shorts_have_sources_and_roles(self):
        for story in v.SHORTS.values():
            self.assertEqual(len(story['scenes']),3)
            self.assertTrue(all('fifa.com' in s for s in story['sources']))
            v.validate_visual_plan(story['scenes'])

    def test_landscape_source_policy(self):
        self.assertTrue(v.landscape_dimensions(1920,1080))
        self.assertTrue(v.landscape_dimensions(1440,1080))
        for w,h in ((1080,1920),(720,720),(640,360),(2560,720)):
            self.assertFalse(v.landscape_dimensions(w,h))
    def test_archive_plan_is_unique_and_has_no_stock(self):
        plan=v.archive.PLAN
        self.assertEqual(len(plan),16)
        photos=[x[0] for scene in plan for x in scene if x]
        self.assertEqual(len(photos),len(set(photos)))
        self.assertGreaterEqual(len(photos),18)
        for i,scene in enumerate(plan,1):
            if None in scene:self.assertIn(i,v.archive.FACTS)

if __name__=='__main__': unittest.main()


