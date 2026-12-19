"""Isolated EP03 documentary render. No uploader or channel credentials."""
import asyncio, hashlib, json, math, re, subprocess
from difflib import SequenceMatcher
from PIL import Image, ImageDraw
import production as p

EP={"year":1934,"number":3,"host":"Italy","winner":"Italy","runner_up":"Czechoslovakia","result":"2–1 (extra time)"}
SOURCES=[
"https://inside.fifa.com/en/news/meazza-stars-unique-greek-tragedy-2303193",
"https://www.fifa.com/en/tournaments/mens/worldcup/articles/italy-1934-1938-champions-stats",
"https://inside.fifa.com/tournaments/mens/worldcup/1934italy/news/pozzo-prepares-azzurri-push-2769391",
"https://inside.fifa.com/en/tournaments/mens/worldcup/2018russia/news/magic-moments-in-all-european-finals",
"https://www.rsssf.org/tables/34f.html",
"https://commons.wikimedia.org/wiki/Category:1934_FIFA_World_Cup"]
def make_map():
    img=Image.new("RGB",(1920,1080),(14,30,40));d=ImageDraw.Draw(img)
    box=(480,140,1460,865); west,south,east,north=6,36,19,48
    def project(lon,lat):
        return (box[0]+(lon-west)/(east-west)*(box[2]-box[0]),box[1]+(north-lat)/(north-south)*(box[3]-box[1]))
    # Natural Earth coastline data in the existing project, cropped to the geographic window.
    panel=Image.new("RGB",(980,725),(14,30,40));pd=ImageDraw.Draw(panel)
    for polygon in p.read("coast_data.json")["atlantic"]:
        pd.polygon([(x-box[0],y-box[1]) for x,y in map(lambda a:project(*a),polygon)],fill=(64,85,87),outline=(125,154,151))
    img.paste(panel,(box[0],box[1]));d=ImageDraw.Draw(img)
    d.text((80,45),"ITALY 1934  /  EIGHT HOST CITIES",font=p.font(48,True),fill=p.GOLD)
    for lon,lat,name,dx,dy in [(9.19,45.46,"MILAN",20,-35),(7.69,45.07,"TURIN",-22,-25),(8.95,44.41,"GENOA",-22,16),(11.34,44.49,"BOLOGNA",24,-30),(13.77,45.65,"TRIESTE",20,-25),(11.25,43.77,"FLORENCE",24,10),(12.49,41.90,"ROME",22,-5),(14.27,40.85,"NAPLES",22,10)]:
        x,y=project(lon,lat);d.ellipse((x-8,y-8,x+8,y+8),fill=p.GOLD)
        d.text((x+dx,y+dy),name,font=p.font(25,True),fill=p.WHITE,anchor="ra" if dx<0 else "la",stroke_width=2,stroke_fill=(14,30,40))
    d.text((85,875),"Geographic context • Natural Earth public domain",font=p.font(26),fill=p.MUTED)
    return img
def score_card(s,i):
    if i==4:return make_map()
    img=Image.new("RGB",(1920,1080),p.BG); d=ImageDraw.Draw(img)
    d.text((100,84),"WORLD CUP CHRONICLES   /   ITALY 1934",font=p.font(31,True),fill=p.GOLD)
    d.text((100,170),s["heading"],font=p.font(64,True),fill=p.WHITE)
    for j,beat in enumerate(s["editorial_beats"]):
        y=310+j*170
        d.rounded_rectangle((100,y,1820,y+130),radius=18,fill=(32,49,60))
        d.ellipse((140,y+48,174,y+82),fill=p.GOLD)
        f,ls=p.fit_lines(d,beat,1530,2,52)
        d.multiline_text((208,y+29),"\n".join(ls),font=f,fill=p.WHITE,spacing=2)
    return img
async def run():
    p.OUT.mkdir(exist_ok=True);p.WORK.mkdir(exist_ok=True)
    scenes=p.read("episode_1934.json");p.validate_script(scenes)
    previous=[]
    for fn in ["episode_intro.json","episode_1930.json"]:
        prior=p.read(fn)
        ratio=SequenceMatcher(None," ".join(s["narration"] for s in prior).lower().split()," ".join(s["narration"] for s in scenes).lower().split(),autojunk=False).ratio()
        if ratio>.35 or scenes[-1]["question"].lower()==prior[-1]["question"].lower():raise RuntimeError("Repeated script")
        previous.append({"file":fn,"word_similarity":ratio})
    p.write(p.OUT/"script.json",{"episode":EP,"scenes":scenes,"sources":SOURCES})
    used=set();hashes=set();fingerprints=set();photos=[[] for _ in scenes];credits=[]
    # Strict exact-title lookup and permissive verified licences only. No generic stock or search substitutes.
    for j in range(2):
        for i,s in enumerate(scenes):
            if not s["files"] or (j and not photos[i]):continue
            photo,credit=p.get_asset({"files":s["files"]},{"year":"intro"},used,hashes,fingerprints)
            if credit:
                photos[i].append((photo,credit));credits.append({"scene":i+1,**credit})
    p.write(p.OUT/"credits.json",credits)
    coverage=sum(bool(a) for a in photos)
    if len(credits)<7 or coverage<6:raise RuntimeError("Too few distinct licensed photographs, declining unrelated substitutes")
    speech=[]
    for i,s in enumerate(scenes,1):
        print(f"Narration {i}/12",flush=True)
        speech.append(await p.speak(s,i,"en-US-ChristopherNeural"))
    tempo,frames=p.speech_timing(speech)
    audio=[];caps=[];clips=[];log=[];shown=set();offset=0
    for i,(s,shots,spoken,n) in enumerate(zip(scenes,photos,speech,frames),1):
        wav,cc=p.render_speech(spoken,tempo,n,i,offset/p.FPS,True)
        audio.append(wav);caps+=cc;offset+=n
        plan=[]
        if i==12:plan=[("question",n,None)]
        elif shots:
            insert= min(7*p.FPS,n//3) if i in (4,5,6,8,10) else 0
            remain=n-insert
            for j,shot in enumerate(shots):
                plan.append(("photo",round((j+1)*remain/len(shots))-round(j*remain/len(shots)),shot))
            if insert:plan.insert(1,("map" if i==4 else "score",insert,None))
        else:plan=[("map" if i==4 else "score",n,None)]
        for j,(kind,count,shot) in enumerate(plan,1):
            frame=p.WORK/f"ep03_{i:02}_{j}.jpg";clip=p.WORK/f"ep03_{i:02}_{j}.mp4";filename=None
            if shot:
                photo,credit=shot;filename=credit["file"]
                if filename in shown:raise RuntimeError("Duplicate photo")
                shown.add(filename)
                image=p.archive_frame(EP,s,i,1 if i==1 and j==1 else 2,photo,credit)
                # Visible provenance, distinct from official motion footage.
                d=ImageDraw.Draw(image);d.text((76,112),"1934 • "+credit["license"],font=p.font(25,True),fill=p.WHITE,stroke_width=2,stroke_fill=(12,15,20))
            elif kind=="question":image=p.viewer_question(EP,s)
            else:image=score_card(s,i)
            image.save(frame,quality=95)
            p.segment(frame,clip,frames=count,reverse=j%2==0,still=kind!="photo" or i==1 and j==1)
            clips.append(clip);log.append({"scene":i,"kind":kind,"file":filename,"frames":count})
        print(f"Edited scene {i}/12",flush=True)
    assert sum(a["frames"] for a in log)==7200 and len(shown)==len(credits)
    p.write(p.OUT/"shot_plan.json",log)
    p.concat(clips,p.WORK/"picture.mp4","video");p.concat(audio,p.WORK/"voice.wav","audio");p.ass(caps,True)
    p.write(p.OUT/"script_comparison.json",previous)
    score=None;mix=[]
    af="[1:a]highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=7,aresample=48000[a]"
    try:
        path,score=p.get_music();mix=["-i",path]
        af="[1:a]highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=7,aresample=48000,asplit=2[vv][side];[2:a]loudnorm=I=-32:TP=-3:LRA=11,aresample=48000,atrim=duration=240,afade=t=in:d=2,afade=t=out:st=235:d=5[m];[m][side]sidechaincompress=threshold=0.035:ratio=3:attack=35:release=350[duck];[vv][duck]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.84[a]"
    except Exception as e:print("Music unavailable; voice only",type(e).__name__)
    p.write(p.OUT/"music_credit.json",score)
    video=p.OUT/"EPISODE_03_ITALY_1934.mp4"
    p.ff("-i",p.WORK/"picture.mp4","-i",p.WORK/"voice.wav",*mix,"-filter_complex_threads","2","-filter_complex",f"[0:v]ass={p.WORK/'captions.ass'}[v];"+af,"-map","[v]","-map","[a]","-t","240","-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-threads","2","-c:a","aac","-b:a","192k","-movflags","+faststart",video)
    report=p.verify(video);report.update({"year":1934,"episode":3,"sha256":hashlib.file_digest(video.open("rb"),"sha256").hexdigest(),"unique_archive_photos":len(shown),"photo_scenes":coverage,"archive_seconds":round(sum(a["frames"] for a in log if a["file"])/30,2),"music":score["title"] if score else None,"caption_font_px":80,"question":scenes[-1]["question"],"no_publish":True})
    p.write(p.OUT/"quality.json",report)
    photo,credit=next(a[0] for a in photos if a);p.archive_frame(EP,scenes[0],1,1,photo,credit).resize((1280,720)).save(p.OUT/"thumbnail.jpg",quality=92)
    desc="Episode 03: Italy 1934. The first World Cup in Europe and the road to Italy's first title.\n\n"+scenes[-1]["question"]+" Tell us in the comments.\n\nHistorical references:\n"+"\n".join(SOURCES)+"\n\nArchival photo credits (reframed and animated):\n"+"\n".join(f"{c['author']} / {c['license']} {c['license_url']} / {c['page']}" for c in credits)
    if score:desc+="\nMusic: "+score["title"]+" / "+score["author"]+" / "+score["license"]+" "+score["license_url"]+" / "+score["page"]
    desc+="\nMap data: Natural Earth (public domain).\n#WorldCup #FootballHistory #Documentary"
    p.write(p.OUT/"metadata.json",{"title":"World Cup Chronicles EP03 | Italy 1934: The Road to the Title","description":desc,"year":1934,"episode":3})
    print(report,flush=True)
if __name__=="__main__":asyncio.run(run())
