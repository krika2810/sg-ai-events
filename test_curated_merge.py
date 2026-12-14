import unittest,importlib.util,copy,json,pathlib
from datetime import datetime, timezone, timedelta
P=pathlib.Path(__file__).parent
s=importlib.util.spec_from_file_location('refresh',P/'refresh.py');r=importlib.util.module_from_spec(s);s.loader.exec_module(r)
class MetaTimestamp(unittest.TestCase):
 def test_refreshed_at_is_utc_and_not_in_the_future(self):
  meta=json.loads((P/'data/meta.json').read_text())
  refreshed=datetime.fromisoformat(meta['refreshed_at'].replace('Z','+00:00'))
  self.assertIsNotNone(refreshed.tzinfo, 'refreshed_at must include a timezone')
  self.assertEqual(refreshed.utcoffset(),timedelta(0), 'refreshed_at must be UTC')
  self.assertLessEqual(refreshed,datetime.now(timezone.utc)+timedelta(minutes=5),
                       'refreshed_at must not be ahead of the real UTC clock')
class CuratedMerge(unittest.TestCase):
 def setUp(self):
  self.live=dict(id='live-id',url='https://lu.ma/same',name='Changed official title',start='2026-12-02T10:00:00Z',end='2026-12-02T13:00:00Z',venue='New live venue',sg=True,virtual=False,kind='luma',source='live',first_seen='2026-11-21',last_seen='2026-11-21')
  self.manual=dict(id='manual-stable-id',url='https://luma.com/same/',name='Old title',start='2025-01-01T00:00:00Z',end='2025-01-01T01:00:00Z',venue='Old stale venue',sg=False,virtual=True,note='Checked condition',fee='S$35',fee_label='Paid event',curated_location_note='Check ticket: venue disagreement',annotation_checked_at='2026-11-20',annotation_sources=['https://luma.com/same'])
 def merge(self,manual=None,old=None):
  kept={'live-id':copy.deepcopy(self.live)};r.merge_curated_events(kept,[manual or self.manual],old or {},'2026-11-21');return next(iter(kept.values()))
 def test_live_schedule_location_win(self):
  e=self.merge()
  for k in ['start','end','venue','sg','virtual','name','last_seen']:self.assertEqual(e[k],self.live[k])
 def test_annotation_and_source_dates_preserved(self):
  e=self.merge()
  for k in ['note','fee','fee_label','curated_location_note','annotation_checked_at','annotation_sources']:self.assertEqual(e[k],self.manual[k])
 def test_existing_id_and_first_seen_stay(self):
  old={'manual-stable-id':dict(self.manual,first_seen='2026-11-06')};e=self.merge(old=old);self.assertEqual(e['id'],'manual-stable-id');self.assertEqual(e['first_seen'],'2026-11-06')
 def test_new_live_id_remains_when_no_prior(self):self.assertEqual(self.merge()['id'],'live-id')
 def test_luma_aliases_query_and_case(self):self.assertEqual(r.event_url_key('https://lu.ma/AbC/?foo=x'),r.event_url_key('https://luma.com/abc'))
 def test_non_luma_domains_not_conflated(self):self.assertNotEqual(r.event_url_key('https://other.com/same'),r.event_url_key('https://lu.ma/same'))
 def test_title_prefix_never_deletes_distinct(self):
  m=dict(self.manual,url='https://lu.ma/different',id='second',name=self.live['name'],start=self.live['start']);k={'live-id':self.live.copy()};r.merge_curated_events(k,[m],{},'2026-11-21');self.assertEqual(len(k),2)
 def test_manual_only_preserves_verification_date(self):
  k={};m=dict(self.manual,last_seen='2026-11-06');r.merge_curated_events(k,[m],{},'2026-11-21');self.assertEqual(next(iter(k.values()))['last_seen'],'2026-11-06')
 def test_real_voice_and_trivia_annotations(self):
  es=json.loads((P/'data/manual-events.json').read_text());manual=[e for e in es if e['id']in ['evt-h4LRoWZJwR7H3Bb','evt-cDvxGxlGoWXA0Vn']];k={}
  for e in manual:k[e['id']]=dict(e,kind='luma',source='live',start='2027-01-01T01:00:00Z',venue='Fresh live venue',note='',fee='')
  r.merge_curated_events(k,manual,{e['id']:e for e in manual},'2026-11-22');self.assertEqual(len(k),2)
  voice=k['evt-h4LRoWZJwR7H3Bb'];trivia=k['evt-cDvxGxlGoWXA0Vn'];self.assertIn('73B',voice['curated_location_note']);self.assertIn('hotspot',voice['note']);self.assertIn('35',trivia['fee']);self.assertEqual(voice['start'],'2027-01-01T01:00:00Z');self.assertEqual(voice['annotation_checked_at'],'2026-11-21T18:51:00+08:00')
class MeetupRelevance(unittest.TestCase):
 def test_generic_jobexpo_not_accepted_from_broad_keywords(self):
  title='AnalyticsCLUB JobExpo Virtual Business, Data & Technology Job Expo'
  description='Global virtual job fair and remote hiring event for professionals, employers, recruiters and career coaches. Tech networking channels include jobs, networking and career discussion.'
  self.assertFalse(r.meetup_ai_relevant(title,description))
  self.assertTrue(r.meetup_is_out_of_scope(title))
  self.assertFalse(r.meetup_is_out_of_scope('Practical AI at AnalyticsClub job fair'))
 def test_ai_meetup_still_accepted(self):
  self.assertTrue(r.meetup_ai_relevant('Analytics Club AI Agents Meetup','Practical agentic AI workflows and LLMs'))
 def test_out_of_scope_series_is_not_restored_from_archive(self):
  old={'meetup-old':dict(id='meetup-old',kind='meetup',name='AnalyticsCLUB JobExpo Virtual Business, Data & Technology Job Expo',url='https://meetup.com/ac-sin/events/old',start='2026-12-04T11:00:00+08:00',end='2026-12-04T14:00:00+08:00')}
  kept={}
  for eid,prev in old.items():
   if prev.get('kind')=='meetup' and r.meetup_is_out_of_scope(prev.get('name')):continue
   kept[eid]=prev
  self.assertNotIn('meetup-old',kept)
class SGInnovateSchedule(unittest.TestCase):
 def test_explicit_end_time_not_assumed_duration(self):
  x=r.sginnovate_schedule('<section class="schedule">Date: 24 Nov 2026 Time: 7:00 PM - 9:30 PM Location: 47 Hill St, Singapore 179365</section>');self.assertEqual(x[1].hour,21);self.assertEqual(x[1].minute,30)
 def test_foreign_physical_rejected_despite_sg_footer(self):
  self.assertIsNone(r.sginnovate_schedule('<section class="schedule">Date: 01 Dec 2026 Time: 10:30 AM - 5:50 PM Location: Kuala Lumpur Convention Centre, Malaysia</section><footer>Singapore</footer>'))
 def test_missing_clocks_not_invented(self):
  self.assertIsNone(r.sginnovate_schedule('<section class="schedule">Start Date: 21 Nov 2026 End Date: 26 Nov 2026 Location: Singapore</section>'))
 def test_online_requires_actual_location(self):
  x=r.sginnovate_schedule('<section class="schedule">Date: 24 Nov 2026 Time: 7:00 PM - 9:00 PM Location: Google Meet</section>');self.assertTrue(x[3]);self.assertFalse(x[4])
 def test_invalid_or_reverse_clock_rejected(self):
  self.assertIsNone(r.sginnovate_schedule('<section class="schedule">Date: 24 Nov 2026 Time: 9:00 PM - 7:00 PM Location: Singapore</section>'))
 def test_same_sginnovate_url(self):
  self.assertEqual(r.event_url_key('https://www.sginnovate.com/event/example'),r.event_url_key('https://sginnovate.com/event/example'))
class UnknownEnd(unittest.TestCase):
 def test_expired_amd_league_is_removed(self):
  es=json.loads((P/'data/events.json').read_text());self.assertFalse(any(x['id']=='manual-amd-ai-league-2026' for x in es))
 def test_closed_concordium_application_not_active(self):
  ids={e['id'] for e in json.loads((P/'data/events.json').read_text())}
  self.assertNotIn('manual-concordium-trusted-agents-2026',ids)
  manual=json.loads((P/'data/manual-events.json').read_text())
  self.assertFalse(any(e['id']=='manual-concordium-trusted-agents-2026' for e in manual))
 def test_concordium_finale_access_unverified_not_listed(self):
  urls={r.event_url_key(e.get('url')) for e in json.loads((P/'data/events.json').read_text())}
  self.assertNotIn(r.event_url_key('https://www.encodeclub.com/programmes/concordium-trusted-agents-hackathon/events/demo-day-finale'),urls)
 def test_live_confirmed_end_clears_uncertainty(self):
  manual=dict(id='id',url='https://luma.com/x',end=None,end_unconfirmed=True,schedule_review_due='2026-11-22');kept={'id':dict(id='id',url='https://lu.ma/x',end='2026-12-05T10:00:00Z',source='live')};r.merge_curated_events(kept,[manual],{},'2026-11-21');self.assertEqual(kept['id']['end'],'2026-12-05T10:00:00Z');self.assertNotIn('end_unconfirmed',kept['id'])
class PlanningCaveats(unittest.TestCase):
 def test_ai_governance_registration_closed_note(self):
  m=dict(id='evt-JUcqkT7kGgvIS7Y',url='https://lu.ma/aic-du-11-24',note='Luma showed registration was closed when checked on 22 Nov 2026; the event remains scheduled online on Google Meet for 24 Nov, 11:00 PM–midnight SGT.',annotation_checked_at='2026-11-22',annotation_sources=['https://luma.com/aic-du-11-24']);e=dict(m,kind='luma',source='live',virtual=True,start='2026-11-24T15:00:00Z',end='2026-11-24T16:00:00Z');kept={e['id']:dict(e)};r.merge_curated_events(kept,[m],{e['id']:e},'2026-11-25');self.assertEqual(kept[e['id']]['url'],'https://lu.ma/aic-du-11-24');self.assertIn('registration was closed',kept[e['id']]['note']);self.assertIn('Google Meet',kept[e['id']]['note'])
 def test_concordium_closed_application_removed_and_deadline_kept_separate(self):
  self.assertFalse(any(x['id']=='manual-concordium-trusted-agents-2026' for x in json.loads((P/'data/events.json').read_text())))
 def test_claude_prerequisite_persists(self):
  es=json.loads((P/'data/manual-events.json').read_text());e=next(x for x in es if x['id']=='evt-GVGgTzF2xmBQris');kept={e['id']:dict(e,kind='luma',source='live',note='')};r.merge_curated_events(kept,[e],{e['id']:e},'2026-11-22');self.assertIn('paid Claude Pro',kept[e['id']]['note']);self.assertIn('Free to attend',kept[e['id']]['note'])
if __name__=='__main__':unittest.main(verbosity=2)
