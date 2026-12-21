"""Transcribe the actual mixed video soundtrack using an independent local model."""
import json,re,hashlib,subprocess
import numpy as np
from pathlib import Path
from difflib import SequenceMatcher
from faster_whisper import WhisperModel

out=Path('output')
expected=json.loads((out/'script.json').read_text())
assert expected['episode']['year']==1966 and expected['episode']['number']==9
video=out/'EPISODE_09_ENGLAND_1966.mp4'
quality=json.loads((out/'quality.json').read_text())
assert hashlib.file_digest(video.open('rb'),'sha256').hexdigest()==quality['sha256']
model=WhisperModel('base.en',device='cpu',compute_type='int8',cpu_threads=4)
raw=subprocess.check_output(['ffmpeg','-v','error','-i',str(video),'-map','0:a:0','-ac','1','-ar','16000','-f','f32le','-'])
audio=np.frombuffer(raw,dtype='<f4').copy()
segments,_=model.transcribe(audio,language='en',beam_size=3,vad_filter=True,condition_on_previous_text=False)
segments=[{'start':round(s.start,2),'end':round(s.end,2),'text':s.text.strip()} for s in segments]
spoken=' '.join(s['text'] for s in segments)
opening=' '.join(s['text'] for s in segments if s['start']<30)
script=' '.join(s['narration'] for s in expected['scenes'])
def normalize(s):
    s=s.lower().replace('1966','nineteen sixty-six').replace('episode 9','episode nine')
    return re.findall(r"[a-z0-9]+",s)
ratio=SequenceMatcher(None,normalize(script),normalize(spoken),autojunk=False).ratio()
start=SequenceMatcher(None,normalize(expected['scenes'][0]['narration'])[:12],normalize(spoken)[:12],autojunk=False).ratio()
intro=' '.join(s['narration'] for s in json.loads(Path('episode_intro.json').read_text()))
intro_ratio=SequenceMatcher(None,normalize(intro),normalize(spoken),autojunk=False).ratio()
assert quality['year']==1966 and abs(quality['duration']-240)<.3
assert quality['unique_archive_photos']>=7 and quality['photo_scenes']>=5
shots=json.loads((out/'shot_plan.json').read_text())
files=[s['file'] for s in shots if s['file']]
assert len(set(files))==len(files) and shots[-1]['kind']=='question'
assert sum(s['frames'] for s in shots)==7200
assert len(shots)>=30 and shots[0]['file'] and any(s['scene']==8 and s['file'] for s in shots)
passed=(intro_ratio<.35 and ratio>=.68 and start>=.6 and 'england' in opening.lower() and bool(re.search(r'episode\s+(nine|9)',opening,re.I)))
record={'voice_model':'faster-whisper base.en, independent ASR','file_sha256':quality['sha256'],'opening':opening,'recognized_script_similarity':round(ratio,4),'opening_word_similarity':round(start,4),'intro_audio_similarity':round(intro_ratio,4),'passed':passed,'segments':segments}
(out/'voice_verification.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n')
(out/'voice_transcript.txt').write_text(spoken+'\n')
print(json.dumps({k:v for k,v in record.items() if k!='segments'},ensure_ascii=False),flush=True)
if not passed:raise RuntimeError('Actual audio did not match the episode-nine script')
quality['audio_transcript_verified']=True
quality['spoken_script_similarity']=round(ratio,4)
(out/'quality.json').write_text(json.dumps(quality,indent=2)+'\n')
quality['quality_gate_passed']=True
(out/'quality.json').write_text(json.dumps(quality,indent=2)+'\n')
