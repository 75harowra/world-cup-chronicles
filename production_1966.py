"""Isolated EP09 documentary render. No uploader or channel credentials."""
import asyncio, hashlib, json, math, re, subprocess
from difflib import SequenceMatcher
from PIL import Image, ImageDraw
import production as p

EP={"year":1966,"number":9,"host":"England","winner":"England","runner_up":"West Germany","result":"4–2"}
SOURCES=[
"https://www.fifa.com/en/articles/england-1966-tournament-review",
"https://inside.fifa.com/en/news/pickles-and-the-stolen-world-cup-2771152",
"https://www.fifa.com/en/articles/portugal-korea-dpr-eusebio-england-1966",
"https://inside.fifa.com/tournaments/mens/worldcup/1966england/news/the-debate-goes-on-2813334",
"https://commons.wikimedia.org/wiki/Category:Final_of_the_1966_FIFA_World_Cup"]
LABELS={
"Jules Rimet trophy replica.jpg":"TROPHY REPLICA / MUSEUM PHOTO, 2009",
"Jules Rimet replica.jpg":"TROPHY REPLICA / MUSEUM PHOTO, 2008",
"Bobby Moore en 1966.jpg":"BOBBY MOORE / 1966–67 COLLECTOR CARD",
"Eusebio (1963).jpg":"EUSEBIO / 1963 TRAINING PORTRAIT",
"Eusebio1965.jpg":"EUSEBIO / 1965 CLUB MATCH",
"Wereldelftal. Eusebio, Bestanddeelnr 915-6596.jpg":"EUSEBIO / 1963 PORTRAIT",
"Bobby Charlton (1966).jpg":"BOBBY CHARLTON / OCTOBER 1966",
"Aankomst Engelse voetbalelftal op Schiphol, Bestanddeelnr 917-2187.jpg":"ENGLAND TEAM / 1965 ARCHIVE",
"England vs germany hurst heads to goal.jpg":"WEMBLEY FINAL / 1966 — ARCHIVAL MATCH PHOTO",
"England germany entering pitch.jpg":"WEMBLEY FINAL / 1966 — TEAMS ENTER",
"England germany entering pitch (better quality).jpg":"WEMBLEY FINAL / 1966 — TEAMS ENTER",
"Argentina v england 1966 worldcup.jpg":"ENGLAND–ARGENTINA / 1966",
"Argentina 1966 rattin.jpg":"ANTONIO RATTIN / 1966 QUARTER-FINAL",
"Rattin expulsado v inglaterra.jpg":"ANTONIO RATTIN / 1966 QUARTER-FINAL",
"World Cup Ball 1966.jpg":"1966 FINAL MATCH BALL / MUSEUM PHOTO, 2009",
"Close-up of the ball from the 1966 World Cup Final (3302542219).jpg":"1966 FINAL MATCH BALL / MUSEUM PHOTO",
"Eng1966 football shirt.jpeg":"1966 ENGLAND SHIRT / MUSEUM PHOTO"
}
def graphic(s,i,j):
    # Every beat is distinct. A graphic is always identified as editorial illustration.
    img=Image.new("RGB",(1920,1080),(12,26,34)); d=ImageDraw.Draw(img)
    tint=(30,55,61)
    d.rectangle((95,110,1825,850),outline=tint,width=4)
    d.line((960,110,960,850),fill=tint,width=3)
    d.ellipse((775,295,1145,665),outline=tint,width=3)
    d.text((84,48),"WORLD CUP CHRONICLES    /    ENGLAND 1966",font=p.font(33,True),fill=p.GOLD)
    d.text((960,162),s["heading"].upper(),font=p.font(43,True),fill=p.WHITE,anchor="mm")
    d.line((840,222,1080,222),fill=p.GOLD,width=5)
    if i==3 and j==2:
        # Latitude/longitude plot: selected host cities at relative geographic positions.
        west,south,east,north=-4.5,50.7,0.8,55.3
        box=(240,260,1220,790)
        def project(lon,lat):
            return (box[0]+(lon-west)/(east-west)*(box[2]-box[0]),box[1]+(north-lat)/(north-south)*(box[3]-box[1]))
        for lon,lat,name,dx,dy in [(-0.28,51.56,"LONDON",20,0),(-2.96,53.44,"LIVERPOOL",-190,-36),(-2.29,53.46,"MANCHESTER",18,-25),(-1.88,52.51,"BIRMINGHAM",18,0),(-1.50,53.41,"SHEFFIELD",18,16),(-1.23,54.56,"MIDDLESBROUGH",20,8),(-1.37,54.92,"SUNDERLAND",20,-35)]:
            x,y=project(lon,lat);d.ellipse((x-8,y-8,x+8,y+8),fill=p.GOLD)
            d.text((x+dx,y+dy),name,font=p.font(24,True),fill=p.WHITE,stroke_width=2,stroke_fill=(12,26,34))
        d.text((1530,365),"16",font=p.font(155,True),fill=p.GOLD,anchor="mm")
        d.text((1530,460),"TEAMS",font=p.font(36,True),fill=p.WHITE,anchor="mm")
        d.text((1530,625),"8",font=p.font(155,True),fill=p.GOLD,anchor="mm")
        d.text((1530,720),"VENUES",font=p.font(36,True),fill=p.WHITE,anchor="mm")
        d.text((105,864),"HOST CITY LOCATIONS • SCHEMATIC PLOT",font=p.font(25,True),fill=p.MUTED)
        return img
    if i==10 and j==1:
        # Illustration only: diagram intentionally does not place the ball beyond the goal line.
        d.line((300,325,1450,325),fill=p.WHITE,width=19)
        d.line((300,325,300,740),fill=p.WHITE,width=19)
        d.line((1450,325,1450,740),fill=p.WHITE,width=19)
        d.line((240,740,1510,740),fill=p.WHITE,width=10)
        d.ellipse((837,245,953,361),fill=p.GOLD,outline=p.WHITE,width=3)
        d.line((895,362,895,615),fill=p.GOLD,width=7)
        d.polygon([(895,655),(873,610),(917,610)],fill=p.GOLD)
        d.text((960,800),"CROSSBAR AND GOAL LINE • CONCEPTUAL DIAGRAM, NOT A RECONSTRUCTION",font=p.font(26,True),fill=p.WHITE,anchor="mm")
        return img
    if i in (4,5,6,7,9,10,11):
        scorebeats={4:[("KOREA DPR","1–0","ITALY"),("PAK DOO-IK","1–0","ITALY"),("KOREA DPR","✓","QUARTER-FINAL")],
        5:[("PORTUGAL","0–3","KOREA DPR"),("EUSEBIO","4","GOALS"),("PORTUGAL","5–3","KOREA DPR")],
        6:[("ENGLAND","1–0","ARGENTINA"),("GEOFF HURST","1","GOAL"),("ENGLAND","✓","SEMI-FINAL")],
        7:[("ENGLAND","2–1","PORTUGAL"),("BOBBY CHARLTON","2","GOALS"),("PORTUGAL","3rd","PLACE")],
        9:[("ENGLAND","0–1","WEST GERMANY"),("ENGLAND","2–1","WEST GERMANY"),("ENGLAND","2–2","WEST GERMANY")],
        10:[("ENGLAND","2–2","WEST GERMANY"),("GOAL GIVEN","3–2","ENGLAND"),("WHO WAS RIGHT?","?","THE DEBATE")],
        11:[("GEOFF HURST","3","GOALS"),("ENGLAND","4–2","WEST GERMANY"),("ENGLAND","1st","WORLD TITLE")]}
        left,score,right=scorebeats[i][min(2,j-1)]
        for x,label in [(420,left),(1500,right)]:
            f,ls=p.fit_lines(d,label,630,2,52)
            d.multiline_text((x,395),"\n".join(ls),font=f,fill=p.WHITE,anchor="ma",align="center",spacing=8)
        d.text((960,510),score,font=p.font(156,True),fill=p.GOLD,anchor="mm")
        d.text((960,768),s["editorial_beats"][min(2,j-1)],font=p.font(43,True),fill=p.WHITE,anchor="mm")
    else:
        f,ls=p.fit_lines(d,s["editorial_beats"][min(2,j-1)],1600,2,100)
        d.multiline_text((960,465),"\n".join(ls),font=f,fill=p.GOLD,anchor="mm",align="center",spacing=10)
        d.text((960,755),s["fact"],font=p.font(39,True),fill=p.WHITE,anchor="mm")
    d.text((105,864),"ORIGINAL EDITORIAL GRAPHIC",font=p.font(25,True),fill=p.MUTED)
    return img
def photo_frame(s,i,j,photo,credit):
    # Remove the generic archive label and replace it with exact provenance.
    image=p.archive_frame(EP,s,i,1 if i==1 and j==1 else 2,photo,credit)
    d=ImageDraw.Draw(image); label=LABELS.get(credit["file"],"CONTEXT PHOTO — SOURCE IN CREDITS")
    d.rectangle((55,42,1830,135),fill=(14,19,23))
    d.text((76,58),label,font=p.font(28,True),fill=p.WHITE)
    d.text((76,100),credit["license"],font=p.font(22),fill=p.MUTED)
    return image
async def run():
    p.OUT.mkdir(exist_ok=True);p.WORK.mkdir(exist_ok=True)
    scenes=p.read("episode_1966.json");p.validate_script(scenes)
    previous=[]
    for fn in ["episode_intro.json","episode_1930.json","episode_1934.json","episode_1938.json","episode_1950.json","episode_1954.json","episode_1958.json","episode_1962.json"]:
        prior=p.read(fn)
        ratio=SequenceMatcher(None," ".join(s["narration"] for s in prior).lower().split()," ".join(s["narration"] for s in scenes).lower().split(),autojunk=False).ratio()
        if ratio>.35 or scenes[-1]["question"].lower()==prior[-1]["question"].lower():raise RuntimeError("Repeated script")
        previous.append({"file":fn,"word_similarity":ratio})
    p.write(p.OUT/"script.json",{"episode":EP,"scenes":scenes,"sources":SOURCES})
    used=set();hashes=set();fingerprints=set();photos=[[] for _ in scenes];credits=[]
    # Strict exact-title lookup and permissive verified licences only. No generic stock or search substitutes.
    for j in range(3):
        for i,s in enumerate(scenes):
            if not s["files"] or (j and (not photos[i] or i==11)):continue
            photo,credit=p.get_asset({"files":s["files"]},{"year":1966,"exact_assets":True},used,hashes,fingerprints)
            if not credit:
                # Legacy original-download fallback, still restricted to the same exact filenames and licence checks.
                photo,credit=p.get_asset({"files":s["files"]},{"year":1962,"exact_assets":True},used,hashes,fingerprints)
            if credit:
                photos[i].append((photo,credit));credits.append({"scene":i+1,**credit})
    p.write(p.OUT/"credits.json",credits)
    coverage=sum(bool(a) for a in photos)
    if len(credits)<7 or coverage<5 or not photos[0] or not photos[7]:raise RuntimeError("Too few distinct licensed photographs, declining unrelated substitutes")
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
        if i==12:
            # Give the viewer question the last eight seconds; begin with a distinct teaser.
            q=min(8*p.FPS,n//2)
            plan=[("graphic",n-q,None,2),("question",q,None,3)]
        else:
            # More cuts than EP08: proportional shot timing, each image exactly once.
            # Scoreboard beats appear in time with the narrated sequence, not random imagery.
            if i in (4,9): sequence=[("graphic",None,1),("graphic",None,2),("graphic",None,3)]
            elif i==10: sequence=[("graphic",None,1)]+[("photo",s,2) for s in shots[:1]]+[("graphic",None,3)]+[("photo",s,3) for s in shots[1:]]
            elif i==1 and shots: sequence=[("photo",shots[0],1),("graphic",None,2)]+[("photo",s,3) for s in shots[1:]]
            elif shots:
                sequence=[("photo",shots[0],1),("graphic",None,2)]
                for shot in shots[1:]: sequence.append(("photo",shot,2))
                sequence.append(("graphic",None,3))
            else: sequence=[("graphic",None,1),("graphic",None,2),("graphic",None,3)]
            for j,(kind,shot,beat) in enumerate(sequence):
                count=round((j+1)*n/len(sequence))-round(j*n/len(sequence))
                plan.append((kind,count,shot,beat))
        for j,(kind,count,shot,beat) in enumerate(plan,1):
            frame=p.WORK/f"ep09_{i:02}_{j}.jpg";clip=p.WORK/f"ep09_{i:02}_{j}.mp4";filename=None
            if shot:
                photo,credit=shot;filename=credit["file"]
                if filename in shown:raise RuntimeError("Duplicate photo")
                shown.add(filename)
                image=photo_frame(s,i,j,photo,credit)
            elif kind=="question":image=p.viewer_question(EP,s)
            else:image=graphic(s,i,beat)
            image.save(frame,quality=95)
            p.segment(frame,clip,frames=count,reverse=j%2==0,still=kind=="question")
            clips.append(clip);log.append({"scene":i,"kind":kind,"file":filename,"frames":count,"beat":beat})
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
    video=p.OUT/"EPISODE_09_ENGLAND_1966.mp4"
    p.ff("-i",p.WORK/"picture.mp4","-i",p.WORK/"voice.wav",*mix,"-filter_complex_threads","2","-filter_complex",f"[0:v]ass={p.WORK/'captions.ass'}[v];"+af,"-map","[v]","-map","[a]","-t","240","-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-threads","2","-c:a","aac","-b:a","192k","-movflags","+faststart",video)
    report=p.verify(video);report.update({"year":1966,"episode":9,"sha256":hashlib.file_digest(video.open("rb"),"sha256").hexdigest(),"unique_archive_photos":len(shown),"photo_scenes":coverage,"archive_seconds":round(sum(a["frames"] for a in log if a["file"])/30,2),"music":score["title"] if score else None,"caption_font_px":80,"question":scenes[-1]["question"],"no_publish":True})
    p.write(p.OUT/"quality.json",report)
    photo,credit=next(a[0] for a in photos if a)
    thumb=p.archive_frame(EP,scenes[0],1,2,photo,credit).resize((1280,720))
    d=ImageDraw.Draw(thumb)
    d.rectangle((0,450,1280,720),fill=(13,19,24))
    d.text((56,471),"ENGLAND 1966",font=p.font(39,True),fill=p.GOLD)
    d.text((53,530),"DID IT CROSS?",font=p.font(85,True),fill=p.WHITE)
    d.text((57,635),"WORLD CUP CHRONICLES  •  EPISODE 09",font=p.font(24,True),fill=p.MUTED)
    thumb.save(p.OUT/"thumbnail.jpg",quality=95)
    desc="Episode 09: England 1966. A stolen trophy, a historic underdog, a spectacular comeback and the disputed Wembley goal that still divides football fans.\n\n"+scenes[-1]["question"]+" Tell us in the comments.\n\nHistorical references:\n"+"\n".join(SOURCES)+"\n\nLicensed photographs (reframed and animated):\n"+"\n".join(f"{c['author']} / {c['license']} {c['license_url']} / {c['page']}" for c in credits)
    if score:desc+="\nMusic: "+score["title"]+" / "+score["author"]+" / "+score["license"]+" "+score["license_url"]+" / "+score["page"]
    desc+="\nScoreboards and diagrams are original editorial graphics; no actual broadcast footage is represented.\n#WorldCup #FootballHistory #England1966"
    p.write(p.OUT/"metadata.json",{"title":"World Cup 1966: The Goal That Divided Football | EP09","description":desc,"year":1966,"episode":9})
    # Inspect representative final rendered frames, with actual subtitles burned in.
    contact=Image.new("RGB",(1536,648),(12,26,34))
    cursor=0
    for i,n in enumerate(frames):
        seek=(cursor+n/2)/p.FPS;cursor+=n
        thumbpath=p.WORK/f"qc_{i+1:02}.jpg"
        p.ff("-ss",str(seek),"-i",video,"-frames:v","1","-vf","scale=384:216","-q:v","3",thumbpath)
        with Image.open(thumbpath) as im:contact.paste(im,((i%4)*384,(i//4)*216))
    contact.save(p.OUT/"contact_sheet.jpg",quality=95)
    print(report,flush=True)
if __name__=="__main__":asyncio.run(run())
