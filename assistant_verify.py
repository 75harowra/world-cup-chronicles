"""Independent check of rendered audio, not just generated text."""
import json,re,hashlib,subprocess
from pathlib import Path
from difflib import SequenceMatcher
import numpy as np
from faster_whisper import WhisperModel
out=Path("output");q=json.loads((out/"quality.json").read_text())
videos=list(out.glob("*.mp4"));assert len(videos)==1
video=videos[0]
with video.open("rb") as f:assert hashlib.file_digest(f,"sha256").hexdigest()==q["sha256"]
if (out/"script.json").exists():
    script=json.loads((out/"script.json").read_text())
    expected=" ".join(x["narration"] for x in script["scenes"])
    assert q["moving_video_ratio"]>=.8 and q["unique_motion_clips"]>=24 and q["archive_photos"]>=5
else:
    from assistant_stadium_short import SCENES
    expected=" ".join(x["voice"] for x in SCENES)
    assert q["moving_video_ratio"]>=.75 and q["unique_video_count"]>=4
model=WhisperModel("base.en",device="cpu",compute_type="int8",cpu_threads=4)
raw=subprocess.check_output(["ffmpeg","-v","error","-i",str(video),"-map","0:a:0","-ac","1","-ar","16000","-f","f32le","-"])
segments,_=model.transcribe(np.frombuffer(raw,dtype="<f4").copy(),language="en",beam_size=3,vad_filter=True,condition_on_previous_text=False)
spoken=" ".join(s.text.strip() for s in segments)
def normalize(s):
    return re.findall(r"[a-z0-9]+",s.lower().replace("1966","nineteen sixty-six").replace("episode 9","episode nine"))
score=SequenceMatcher(None,normalize(expected),normalize(spoken),autojunk=False).ratio()
start=SequenceMatcher(None,normalize(expected)[:12],normalize(spoken)[:12],autojunk=False).ratio()
(out/"voice_transcript.txt").write_text(spoken+"\n",encoding="utf-8")
q.update({"actual_spoken_script_similarity":round(score,4),"opening_similarity":round(start,4),"quality_gate_passed":score>=.68 and start>=.6})
(out/"quality.json").write_text(json.dumps(q,indent=2)+"\n")
print(q,flush=True)
if not q["quality_gate_passed"]:raise RuntimeError("Audio verification failed")
