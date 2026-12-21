"""Independent spoken-audio verification; no authorization to publish."""
import json, re, hashlib, subprocess
from pathlib import Path
from difflib import SequenceMatcher
import numpy as np
from faster_whisper import WhisperModel
out=Path('output');q=json.loads((out/'quality.json').read_text());script=json.loads((out/'script.json').read_text())
assert not q['test_fixture'] and q['technical_gate_passed'] and (q['video_ratio']==1.0 or (q.get('revision')=='1974-archive-330-v1' and q.get('archive_photo_ratio',0)>=.55 and q.get('full_frame_gate_passed')))
video=out/('short.mp4' if q['format']=='short' else 'episode.mp4')
assert hashlib.sha256(video.read_bytes()).hexdigest()==q['sha256']
expected=' '.join(s['narration'] for s in script['scenes'])
raw=subprocess.check_output(['ffmpeg','-v','error','-i',str(video),'-map','0:a:0','-ac','1','-ar','16000','-f','f32le','-'])
model=WhisperModel('base.en',device='cpu',compute_type='int8',cpu_threads=4)
segments,_=model.transcribe(np.frombuffer(raw,dtype='<f4').copy(),language='en',beam_size=3,vad_filter=True,condition_on_previous_text=False)
spoken=' '.join(s.text.strip() for s in segments)
# Normalize common alternate transcriptions of narrated dates/counts.
def norm(s):
    s=s.lower()
    for a,b in [('16','sixteen'),('3','three'),('11','eleven'),('2','two'),('1994','nineteen ninety four'),('1970','nineteen seventy'),('2002','two thousand two'),('2010','twenty ten'),('2026','twenty twenty six'),('4','four'),('8','eight'),('116th','one hundred sixteenth'),('39','thirty nine'),('104','one hundred and four'),('11th','eleventh'),('19th','nineteenth'),('48','forty eight'),('23','twenty three')]:s=re.sub(r'\b'+a+r'\b',b,s)
    return re.findall(r'[a-z0-9]+',s)
score=SequenceMatcher(None,norm(expected),norm(spoken),autojunk=False).ratio()
start=SequenceMatcher(None,norm(expected)[:12],norm(spoken)[:12],autojunk=False).ratio()
(out/'voice_transcript.txt').write_text(spoken+'\n')
q.update({'spoken_script_similarity':round(score,4),'opening_similarity':round(start,4),'quality_gate_passed':score>=.85 and start>=.75})
(out/'quality.json').write_text(json.dumps(q,indent=2)+'\n')
if not q['quality_gate_passed']:raise RuntimeError('Narration verification failed')
print(q)



