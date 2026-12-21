"""World Cup Chronicles motion-first assistant. Preview only; no upload credentials."""
import argparse, asyncio, hashlib, json, math, re, threading
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps
import assistant_core as p
import assistant_stadium_short as stock

LABELS={
"Jules Rimet trophy replica.jpg":"TROPHY REPLICA / MUSEUM PHOTO, 2009",
"Jules Rimet replica.jpg":"TROPHY REPLICA / MUSEUM PHOTO, 2008",
"Bobby Moore en 1966.jpg":"BOBBY MOORE / 1966–67 COLLECTOR CARD",
"Eusebio (1963).jpg":"EUSEBIO / 1963 PORTRAIT",
"Eusebio1965.jpg":"EUSEBIO / 1965 CLUB MATCH",
"Wereldelftal. Eusebio, Bestanddeelnr 915-6596.jpg":"EUSEBIO / 1963 PORTRAIT",
"Bobby Charlton (1966).jpg":"BOBBY CHARLTON / OCTOBER 1966",
"Aankomst Engelse voetbalelftal op Schiphol, Bestanddeelnr 917-2187.jpg":"ENGLAND TEAM / 1965 ARCHIVE",
"England vs germany hurst heads to goal.jpg":"WEMBLEY FINAL / 1966 ARCHIVAL PHOTOGRAPH",
"England germany entering pitch.jpg":"WEMBLEY FINAL / 1966 — TEAMS ENTER",
"England germany entering pitch (better quality).jpg":"WEMBLEY FINAL / 1966 — TEAMS ENTER",
"Argentina v england 1966 worldcup.jpg":"ENGLAND–ARGENTINA / 1966",
"Argentina 1966 rattin.jpg":"ANTONIO RATTIN / 1966 QUARTER-FINAL",
"Rattin expulsado v inglaterra.jpg":"ANTONIO RATTIN / 1966 QUARTER-FINAL",
"World Cup Ball 1966.jpg":"1966 FINAL BALL / MUSEUM PHOTO, 2009",
"Close-up of the ball from the 1966 World Cup Final (3302542219).jpg":"1966 FINAL BALL / MUSEUM PHOTO",
"Eng1966 football shirt.jpeg":"1966 ENGLAND SHIRT / MUSEUM PHOTO"}
FALLBACK={"goal":["kick","ball"],"kick":["goal","skill"],"skill":["kick","training"],"match":["training","skill"],"crowd":["stadium","fans"],"stadium":["crowd"],"team":["training"],"fans":["crowd"],"london":[],"dog":[]}
def digest(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def load_brief(topic):
    if not re.fullmatch(r"\d{4}",topic):raise ValueError("Choose an explicit tournament year.")
    file=p.ROOT/"assistant_briefs"/f"{topic}.json"
    if not file.exists():raise ValueError("Year needs an approved, sourced brief; no invented historical content.")
    brief=json.loads(file.read_text())
    p.validate_script(brief["scenes"])
    assert brief["episode"]["year"]==int(topic) and brief["sources"]
    for s in brief["scenes"]:
        assert len(s["motion"])==2 and all(c in POOLS for c in s["motion"])
    return brief
POOLS=p.read("assistant_assets.json")
def plate(scene, title, label, ep, question=False):
    image=Image.new("RGBA",(1920,1080));d=ImageDraw.Draw(image)
    for y in range(225):d.line((0,y,1920,y),fill=(6,10,15,int(200*(1-y/225))))
    for y in range(880,1080):d.line((0,y,1920,y),fill=(5,7,10,int(165*(y-880)/200)))
    d.rectangle((64,45,74,175),fill=(245,55,64,255))
    d.text((98,45),f"WORLD CUP CHRONICLES  /  {ep['year']}",font=p.font(28,True),fill=(235,235,235,255))
    d.text((98,83),title.upper(),font=p.font(52,True),fill=(255,255,255,255),stroke_width=1,stroke_fill=(0,0,0,255))
    d.text((98,151),scene["fact"],font=p.font(34,True),fill=(255,205,130,255))
    d.rounded_rectangle((64,833,1856,883),radius=8,fill=(10,14,20,190))
    d.text((88,858),label,font=p.font(25,True),fill=(245,245,245,255),anchor="lm")
    if question:
        d.rounded_rectangle((95,355,1825,645),radius=15,fill=(8,13,22,191))
        f,lines=p.fit_lines(d,scene["question"],1600,3,78)
        d.multiline_text((960,480),"\n".join(lines),font=f,fill=(255,255,255,255),align="center",anchor="mm",spacing=8)
        d.text((960,602),"COMMENT BELOW",font=p.font(31,True),fill=(255,90,90,255),anchor="mm")
    return image
def motion_clip(src,target,overlay,frames):
    sec=frames/30
    available=p.duration(src);slow=max(1,(sec+.17)/available)
    if slow>1.3:raise RuntimeError("Motion clip too short")
    p.ff("-i",src,"-loop","1","-i",overlay,"-filter_complex_threads","2","-filter_complex",f"[0:v]setpts={slow:.6f}*PTS,scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,setsar=1,fps=30[bg];[bg][1:v]overlay=shortest=1[v]","-map","[v]","-frames:v",frames,"-an","-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-threads","2",target)
    if abs(p.duration(target)-sec)>.12:raise RuntimeError("Incomplete moving footage")
def choose_motion(tasks):
    lock=threading.Lock();claimed=set();hashes=set()
    # Claim and verify unique stock footage, no loops or arbitrary internet footage.
    def choose(task):
        i,j,cat,frames=task;want=frames/30
        for category in [cat]+FALLBACK.get(cat,[]):
            for item in POOLS[category]:
                ident,fps,slug=item
                with lock:
                    if ident in claimed:continue
                    claimed.add(ident)
                path=stock.WORK/f"motion_{ident}.mp4"
                # Prefer compact 720p official source; exact ID's download endpoint is a fallback.
                urls=[f"https://videos.pexels.com/video-files/{ident}/{ident}-hd_1280_720_{r}fps.mp4" for r in dict.fromkeys([fps,24,30,25,60])]
                urls += [f"https://www.pexels.com/download/video/{ident}/"]
                urls += [f"https://videos.pexels.com/video-files/{ident}/{ident}-hd_1920_1080_{r}fps.mp4" for r in dict.fromkeys([fps,24,30,25,60])]
                for url in urls:
                    try:
                        stock.download(url,path,limit=120*1024*1024)
                        v=next(x for x in p.probe(path)["streams"] if x["codec_type"]=="video")
                        if v["width"]/v["height"]<1.38 or min(v["width"],v["height"])<680 or p.duration(path)<(want+.17)/1.3:raise ValueError("Unsuitable clip dimensions/duration")
                        sha=digest(path)
                        with lock:
                            if sha in hashes:raise ValueError("Repeated footage")
                            hashes.add(sha)
                        credit={"file":str(ident),"page":f"https://www.pexels.com/video/{slug}-{ident}/","license":"Pexels License","license_url":"https://www.pexels.com/license/","source_url":url,"sha256":sha,"category":category,"note":"Contextual modern footage, not historical match film"}
                        print(f"Verified motion scene {i+1} shot {j+1}: {category} {ident}",flush=True)
                        return (i,j),(path,credit)
                    except Exception:
                        path.unlink(missing_ok=True)
            # Topic-specific fallbacks only.
        raise RuntimeError(f"No suitable distinct motion source for scene {i+1}: {cat}; no slideshow fallback")
    with ThreadPoolExecutor(max_workers=6) as pool:return dict(pool.map(choose,tasks))
async def render_episode(topic):
    brief=load_brief(topic);ep=brief["episode"];scenes=brief["scenes"]
    p.OUT.mkdir(exist_ok=True);p.WORK.mkdir(exist_ok=True);stock.WORK=p.WORK
    past=[]
    for path in p.ROOT.glob("episode_*.json"):
        if path.stem==f"episode_{topic}":continue
        prior=json.loads(path.read_text())
        if not isinstance(prior,list):continue
        sim=SequenceMatcher(None," ".join(s["narration"] for s in prior).lower().split()," ".join(s["narration"] for s in scenes).lower().split(),autojunk=False).ratio()
        if sim>.35:raise RuntimeError("Repeated narration")
        past.append({"file":path.name,"similarity":round(sim,4)})
    p.write(p.OUT/"script.json",brief)
    used=set();hashes=set();fingerprints=set();photos={};credits=[]
    for i,s in enumerate(scenes):
        if not s.get("files"):continue
        photo,credit=p.get_asset(s,{"year":ep["year"],"exact_assets":True},used,hashes,fingerprints)
        if credit:
            photos[i]=(photo,credit);credits.append({"scene":i+1,"kind":"archive_photo",**credit})
    if len(photos)<5 or 0 not in photos or 7 not in photos:raise RuntimeError("Insufficient verified historical context.")
    speech=[]
    for i,s in enumerate(scenes,1):
        print(f"Generating narration {i}/12",flush=True);speech.append(await p.speak(s,i,"en-US-ChristopherNeural"))
    tempo,frames=p.speech_timing(speech);tasks=[];plans=[]
    for i,(s,n) in enumerate(zip(scenes,frames)):
        # Maximum 3 seconds of stills per scene; remaining 2 shots are real moving video.
        ph=min(90,n//7) if i in photos else 0
        a=(n-ph)//2;b=n-ph-a
        tasks.extend([(i,0,s["motion"][0],a),(i,1,s["motion"][1],b)])
        plans.append((ph,a,b))
    assets=choose_motion(tasks)
    clips=[];audio=[];captions=[];offset=0;log=[]
    for i,(s,spoken,n) in enumerate(zip(scenes,speech,frames)):
        wav,cap=p.render_speech(spoken,tempo,n,i+1,offset/30,True);audio.append(wav);captions+=cap;offset+=n
        ph,a,b=plans[i]
        # Context photo between two motion clips; opening hooks immediately with real motion.
        for j,count in [(0,a),(-1,ph),(1,b)]:
            if not count:continue
            clip=p.WORK/f"scene_{i:02d}_{j+1}.mp4"
            if j<0:
                photo,credit=photos[i];label=LABELS.get(credit["file"],"HISTORICAL CONTEXT PHOTO / SOURCE IN CREDITS")
                base=ImageOps.contain(photo,(1780,850));im=Image.new("RGB",(1920,1080),(12,17,25));im.paste(base,((1920-base.width)//2,(1080-base.height)//2))
                im=Image.alpha_composite(im.convert("RGBA"),plate(s,s["heading"],label,ep)).convert("RGB")
                frame=p.WORK/f"photo_{i}.jpg";im.save(frame,quality=95);p.segment(frame,clip,frames=count,still=True)
                name=credit["file"];kind="photo"
            else:
                src,credit=assets[(i,j)];label="MODERN CONTEXT FOOTAGE — NOT HISTORICAL MATCH FILM"
                if s["motion"][j]=="dog":label="ILLUSTRATIVE DOG FOOTAGE — NOT PICKLES"
                elif s["motion"][j]=="london":label="MODERN LONDON — NOT 1966"
                over=p.WORK/f"plate_{i}_{j}.png";plate(s,s["heading"],label,ep,i==len(scenes)-1 and j==1).save(over)
                motion_clip(src,clip,over,count);name=credit["file"];kind="video"
                credits.append({"scene":i+1,"kind":"motion","seconds":round(count/30,3),**credit})
            clips.append(clip);log.append({"scene":i+1,"kind":kind,"file":name,"frames":count})
        print(f"Edited scene {i+1}/12",flush=True)
    total=sum(x["frames"] for x in log);moved=sum(x["frames"] for x in log if x["kind"]=="video");files=[x["file"] for x in log]
    assert total==7200 and len(files)==len(set(files)) and moved/total>=.8
    p.write(p.OUT/"shot_plan.json",log);p.write(p.OUT/"script_comparison.json",past)
    p.concat(clips,p.WORK/"picture.mp4","video");p.concat(audio,p.WORK/"voice.wav","audio");p.ass(captions,True)
    score=None;mix=[];af="[1:a]highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=7,aresample=48000[a]"
    try:
        path,score=p.get_music();mix=["-i",path]
        af="[1:a]highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=7,aresample=48000,asplit=2[vv][side];[2:a]loudnorm=I=-32:TP=-3:LRA=11,aresample=48000,atrim=duration=240,afade=t=out:st=235:d=5[m];[m][side]sidechaincompress=threshold=0.035:ratio=3:attack=35:release=350[duck];[vv][duck]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.84[a]"
    except Exception:print("Music unavailable, using narration only",flush=True)
    video=p.OUT/f"EPISODE_{ep['number']:02d}_{ep['host'].upper()}_{topic}_MOTION.mp4"
    p.ff("-i",p.WORK/"picture.mp4","-i",p.WORK/"voice.wav",*mix,"-filter_complex_threads","2","-filter_complex",f"[0:v]ass={p.WORK/'captions.ass'}[v];"+af,"-map","[v]","-map","[a]","-t","240","-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-threads","2","-c:a","aac","-b:a","192k","-movflags","+faststart",video)
    report=p.verify(video);report.update({"video":video.name,"year":ep["year"],"episode":ep["number"],"sha256":digest(video),"moving_video_ratio":moved/total,"unique_motion_clips":sum(x["kind"]=="video" for x in log),"archive_photos":len(photos),"no_publish":True,"quality_gate_passed":False})
    p.write(p.OUT/"quality.json",report);p.write(p.OUT/"credits.json",{"assets":credits,"music":score,"sources":brief["sources"]})
    description=brief["title"]+"\n\n"+scenes[-1]["question"]+"\nTell us in the comments. Subscribe to World Cup Chronicles.\n\n#WorldCup #FootballHistory #FIFAWorldCup\n\nHistorical context photographs and illustrative modern footage, not original match broadcasts. Sources: "+", ".join(brief["sources"])+"\n\n"+"\n".join(f"{c.get('author','Pexels creator')} — {c['page']} — {c['license']}" for c in credits)
    if score:description+=f"\nMusic: {score['author']} — {score['title']} — {score['license_url']}"
    (p.OUT/"DESCRIPTION.txt").write_text(description,encoding="utf-8")
    photo,credit=photos[0];thumb=p.archive_frame(ep,scenes[0],1,2,photo,credit).resize((1280,720));d=ImageDraw.Draw(thumb);d.rectangle((0,470,1280,720),fill=(11,15,21));d.text((55,490),f"{ep['host'].upper()} {topic}",font=p.font(44,True),fill=(255,255,255));d.text((55,560),"THE CONTROVERSIAL GOAL",font=p.font(59,True),fill=(255,70,70));thumb.save(p.OUT/"THUMBNAIL.jpg",quality=95)
    print(report,flush=True)
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--mode",choices=["episode","short","draft","check"],required=True);parser.add_argument("--topic",required=True);args=parser.parse_args()
    if args.mode=="check":
        load_brief("1966");print("Approved brief, motion pools, entrypoint valid");return
    if args.mode=="episode":asyncio.run(render_episode(args.topic))
    elif args.mode=="short":
        if args.topic!="16-stadiums":raise ValueError("Other short topics are paused, awaiting owner approval.")
        asyncio.run(stock.main())
    else:
        # A draft is not an approved brief; never render it automatically.
        if not re.fullmatch(r"\d{4}",args.topic):raise ValueError("Use a tournament year.")
        ep=p.next_episode(args.topic);scenes,sources=p.make_script(ep);p.OUT.mkdir(exist_ok=True);p.write(p.OUT/"DRAFT_REVIEW_REQUIRED.json",{"episode":ep,"scenes":scenes,"sources":sources,"approved":False,"note":"Fact-check and assign exact archival photographs and motion categories before rendering."})
if __name__=="__main__":main()
