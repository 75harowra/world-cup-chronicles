"""Private 2026 stadiums vertical short. Only real contextual video and exact stadium photo."""
import asyncio, json, math, hashlib, subprocess, re, urllib.parse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import requests, edge_tts
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageEnhance
import assistant_core as p

OUT=Path("output"); WORK=Path("stadium_work"); OUT.mkdir(exist_ok=True); WORK.mkdir(exist_ok=True)
W,H,FPS=1080,1920,30
SOURCES=[
"https://legal.fifa.com/organisation/news/fifa-world-cup-stadium-capacities-confirmed",
"https://www.fifa.com/en/tournaments/mens/worldcup/canadamexicousa2026/articles/overall-tournament-review-spain-argentina",
"https://tickets.fifa.com/organisation/news/new-york-jersey-stadium-spain-world-champions-mbappe-haaland"]
SCENES=[
{"voice":"One World Cup. Three countries. Sixteen stadiums.","big":"16","small":"STADIUMS?!","sub":"THE FIRST 3-NATION WORLD CUP","type":"video"},
{"voice":"Eleven venues in the United States, three in Mexico, and two in Canada.","big":"11 / 3 / 2","small":"USA  •  MEXICO  •  CANADA","sub":"16 venues across North America","type":"video"},
{"voice":"The final was played at MetLife Stadium in New Jersey.","big":"THE FINAL","small":"METLIFE STADIUM","sub":"East Rutherford, New Jersey","type":"photo"},
{"voice":"Its official World Cup capacity was eighty thousand six hundred and sixty-three.","big":"80,663","small":"OFFICIAL CAPACITY","sub":"The New York New Jersey final venue","type":"video"},
{"voice":"Which stadium was your favorite? Follow World Cup Chronicles.","big":"YOUR PICK?","small":"COMMENT BELOW","sub":"WORLD CUP CHRONICLES","type":"video"}
]
# Each candidate is a reviewed Pexels video page, not an arbitrary result from a search API.
POOLS={
0:[(31472382,24,"aerial-view-of-a-busy-soccer-stadium-event"),(8938604,25,"a-drone-footage-of-a-football-field"),(2657257,24,"soccer-game-in-a-stadium")],
1:[(8939228,25,"aerial-footage-of-a-football-stadium"),(29547657,30,"aerial-view-of-empty-soccer-stadium"),(30845035,30,"aerial-view-of-soccer-stadium-in-urban-area")],
3:[(40059252,25,"vibrant-soccer-stadium-crowded-with-fans"),(34686030,60,"vibrant-soccer-stadium-crowd-during-daytime-match"),(31472383,24,"aerial-view-of-a-vibrant-soccer-stadium-event")],
4:[(32175871,24,"aerial-view-of-soccer-match-in-stadium"),(9502511,24,"person-kicking-the-soccer-ball"),(11271602,25,"men-playing-football")]
}
FALLBACKS={
0:["Football supporters.webm"],
1:["CINvNSH 2018-10-20 - The Bailey (47561109171).webm"],
3:["CINvNSH 2018-10-20 - The Bailey (47561109171).webm","Football supporters.webm"],
4:["Football supporters.webm","CINvNSH 2018-10-20 - The Bailey (47561109171).webm"]
}
def run(*a):
    subprocess.run(["ffmpeg","-v","error","-y",*map(str,a)],check=True)
def probe(path):
    return json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(path)]))
def duration(path):return float(probe(path)["format"]["duration"])
def valid_video(path,need):
    try:
        info=probe(path);v=next(s for s in info["streams"] if s["codec_type"]=="video")
        return min(v["width"],v["height"])>=680 and float(info["format"]["duration"])>=need+.1
    except Exception:return False
def download(url,path,limit=110*1024*1024):
    headers={"User-Agent":"Mozilla/5.0 (compatible; WorldCupChronicles editorial preview)","Accept":"video/*,*/*"}
    with requests.get(url,headers=headers,stream=True,timeout=(8,28),allow_redirects=True) as response:
        response.raise_for_status()
        if int(response.headers.get("Content-Length",0))>limit:raise RuntimeError("Too large")
        if "text/html" in response.headers.get("Content-Type",""):raise RuntimeError("HTML")
        size=0
        with path.open("wb") as file:
            for data in response.iter_content(256*1024):
                size+=len(data)
                if size>limit:raise RuntimeError("Too large")
                file.write(data)
def pexels(candidate,need):
    ident,fps,slug=candidate; path=WORK/f"pexels_{ident}.mp4"
    source=f"https://www.pexels.com/video/{slug}-{ident}/"
    # Exact official CDN variants for the reviewed video ID, then its official free download endpoint.
    rates=list(dict.fromkeys([fps,25,30,24,60]))
    urls=[f"https://videos.pexels.com/video-files/{ident}/{ident}-hd_{w}_{h}_{r}fps.mp4" for w,h in [(1920,1080),(1280,720)] for r in rates]
    urls += [f"https://www.pexels.com/download/video/{ident}/"]
    for url in urls:
        try:
            download(url,path)
            if valid_video(path,need):
                print("Verified moving clip",ident,flush=True)
                return path,{"file":str(ident),"page":source,"license":"Pexels License","license_url":"https://www.pexels.com/license/","note":"Contextual stadium / football footage, not 2026 match broadcast.","source_url":url}
        except Exception:pass
        path.unlink(missing_ok=True)
    return None
def commons_video(name,need):
    title="File:"+name
    data=p.request(p.COMMONS,{"action":"query","titles":title,"prop":"imageinfo","iiprop":"url|mime|size|extmetadata","format":"json","redirects":1})
    page=next(iter(data["query"]["pages"].values())); info=page["imageinfo"][0]; meta=info["extmetadata"]
    lic=p.license_ok(meta); author=p.text(meta.get("Artist",{}).get("value"))
    if p.title_key(page["title"])!=p.title_key(title) or not lic or "BY-SA" in lic[0] or not author or not info["mime"].startswith("video/"):raise RuntimeError("Licence or exact title not accepted")
    path=WORK/(hashlib.sha256(name.encode()).hexdigest()[:14]+".webm")
    if info.get("size",0)>110*1024*1024:raise RuntimeError("Too large")
    path.write_bytes(p.request(info["url"],binary=True))
    if not valid_video(path,need):raise RuntimeError("Clip too short or too low res")
    return path,{"file":name,"page":info["descriptionurl"],"author":author,"license":lic[0],"license_url":lic[1],"note":"Contextual supporters footage; muted, cropped."}
def font(s):return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",s)
def fit(d,t,start,width=930):
    while start>25 and d.textlength(t,font=font(start))>width:start-=2
    return font(start)
def overlay(s,i):
    im=Image.new("RGBA",(W,H)); d=ImageDraw.Draw(im)
    # Dark gradient behind large numeric storytelling while live motion stays visible.
    for y in range(H):
        a=int(100+65*max(0,1-abs(y-900)/600))
        d.line((0,y,W,y),fill=(0,5,13,a))
    d.rounded_rectangle((76,132,1004,224),radius=18,fill=(16,18,24,220))
    d.text((540,178),"WORLD CUP 2026",font=font(43),fill=(255,255,255),anchor="mm")
    d.rectangle((84,247,996,257),fill=(239,53,60))
    big=s["big"]; sm=s["small"];sub=s["sub"]
    d.text((540,820),big,font=fit(d,big,250),fill=(255,255,255),anchor="mm",stroke_width=5,stroke_fill=(15,20,25))
    d.text((540,1045),sm,font=fit(d,sm,76),fill=(255,54,60),anchor="mm",stroke_width=3,stroke_fill=(10,15,20))
    d.text((540,1210),sub,font=fit(d,sub,48),fill=(255,255,255),anchor="mm",stroke_width=2,stroke_fill=(10,15,20))
    label="METLIFE STADIUM • 2026 PHOTO" if s["type"]=="photo" else "ILLUSTRATIVE STADIUM FOOTAGE"
    d.text((76,1520),label,font=fit(d,label,29),fill=(225,225,225),stroke_width=2,stroke_fill=(0,0,0))
    path=WORK/f"overlay{i}.png";im.save(path);return path
async def narrate():
    result=[]
    for i,s in enumerate(SCENES):
        mp=WORK/f"voice{i}.mp3"
        await edge_tts.Communicate(s["voice"],"en-US-ChristopherNeural",rate="+7%").save(str(mp))
        sec=duration(mp); frames=math.ceil((sec+.36)*30); length=frames/30
        wav=WORK/f"voice{i}.wav";run("-i",mp,"-af","apad","-t",length,"-ar","48000","-ac","1","-c:a","pcm_s16le",wav)
        result.append((wav,frames))
    return result
def visual(source,over,target,frames,photo=False):
    sec=frames/30
    if photo:
        # Slow camera push on the exact licensed MetLife still, explicitly labelled.
        run("-loop","1","-i",source,"-loop","1","-i",over,"-filter_complex_threads","2","-filter_complex",f"[0:v]scale=2160:3840:force_original_aspect_ratio=increase,crop=2160:3840,zoompan=z='1.02+0.07*on/{frames}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s=1080x1920:fps=30[bg];[bg][1:v]overlay=0:0:shortest=1[v]","-map","[v]","-frames:v",frames,"-an","-c:v","libx264","-preset","veryfast","-crf","20","-threads","2","-pix_fmt","yuv420p",target)
    else:
        run("-i",source,"-loop","1","-i",over,"-filter_complex_threads","2","-filter_complex","[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,setsar=1[bg];[bg][1:v]overlay=0:0:shortest=1[v]","-map","[v]","-frames:v",frames,"-an","-c:v","libx264","-preset","veryfast","-crf","20","-threads","2","-pix_fmt","yuv420p",target)
    if abs(duration(target)-sec)>.12:raise RuntimeError("Clip incomplete")
def concat(inputs,target,audio=False):
    listing=WORK/("voice-list.txt" if audio else "picture-list.txt")
    listing.write_text("".join(f"file '{x.resolve()}'\n" for x in inputs))
    run("-f","concat","-safe","0","-i",listing,"-c:a" if audio else "-c","pcm_s16le" if audio else "copy",target)
async def main():
    voices=await narrate()
    # Parallel downloads, exact scene-specific pools only.
    def find(i):
        need=voices[i][1]/30
        for c in POOLS[i]:
            a=pexels(c,need)
            if a:return a
        return None
    with ThreadPoolExecutor(max_workers=4) as executor:
        results=dict(zip(POOLS,executor.map(find,POOLS)))
    used=set()
    for i in POOLS:
        if results[i] is None:
            for name in FALLBACKS[i]:
                if name in used:continue
                try:results[i]=commons_video(name,voices[i][1]/30);used.add(name);break
                except Exception as e:print("Commons fallback",type(e).__name__)
        if results[i] is None:raise RuntimeError(f"No valid moving clip for scene {i+1}")
    p.OUT=OUT;p.WORK=WORK
    names=["MetLife Stadium Exterior, 2026 FIFA World Cup (June 20, 2026) (cropped).jpg","MetLife Stadium Exterior, 2026 FIFA World Cup (June 20, 2026).jpg"]
    pic,credit=p.get_asset({"files":names},{"year":1962,"exact_assets":True},set(),set(),set())
    if not credit:raise RuntimeError("Exact MetLife image unavailable")
    path=WORK/"metlife.jpg";pic.save(path,quality=95);results[2]=(path,credit)
    clips=[];credits=[];framesum=0;video_frames=0
    hashes=set()
    for i,s in enumerate(SCENES):
        src,c=results[i];frames=voices[i][1];digest=hashlib.sha256(src.read_bytes()).hexdigest()
        if digest in hashes:raise RuntimeError("Repeated footage")
        hashes.add(digest);framesum+=frames
        if s["type"]=="video":video_frames+=frames
        clip=WORK/f"clip{i}.mp4";visual(src,overlay(s,i),clip,frames,s["type"]=="photo");clips.append(clip)
        credits.append({"scene":i+1,"duration_s":round(frames/30,3),"type":s["type"],**c})
        print("Rendered scene",i+1,flush=True)
    motion_ratio=video_frames/framesum
    if motion_ratio<.75:raise RuntimeError("Moving footage ratio below 75 percent")
    pic=WORK/"assembled.mp4";voice=WORK/"assembled.wav";concat(clips,pic);concat([x[0] for x in voices],voice,True)
    video=OUT/"WORLD_CUP_2026_16_STADIUMS.mp4";music_credit=None
    try:score,music_credit=p.get_music()
    except Exception:score=None
    if score:
        run("-i",pic,"-i",voice,"-i",score,"-filter_complex",f"[1:a]volume=1.0,asplit=2[v][side];[2:a]volume=0.11,atrim=duration={framesum/30},afade=t=out:st={max(0,framesum/30-1.5)}:d=1.5[m];[m][side]sidechaincompress=threshold=0.03:ratio=4[d];[v][d]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.92[a]","-map","0:v","-map","[a]","-c:v","copy","-c:a","aac","-b:a","160k","-t",framesum/30,"-movflags","+faststart",video)
    else:run("-i",pic,"-i",voice,"-map","0:v","-map","1:a","-c:v","copy","-c:a","aac","-b:a","160k","-t",framesum/30,"-movflags","+faststart",video)
    v=probe(video);stream=next(x for x in v["streams"] if x["codec_type"]=="video");audio=next(x for x in v["streams"] if x["codec_type"]=="audio")
    assert (stream["width"],stream["height"])==(1080,1920) and 17<=duration(video)<=33
    assert float(audio.get("duration",duration(video)))>=duration(video)-.3
    report={"duration":duration(video),"width":1080,"height":1920,"moving_video_ratio":motion_ratio,"unique_video_count":4,"sha256":hashlib.sha256(video.read_bytes()).hexdigest(),"no_publish":True}
    (OUT/"quality.json").write_text(json.dumps(report,indent=2))
    (OUT/"credits.json").write_text(json.dumps({"clips":credits,"music":music_credit,"facts":SOURCES},ensure_ascii=False,indent=2))
    description="16 stadiums. 3 countries. The largest FIFA World Cup ever. Which venue was your favourite?\n\n#WorldCup2026 #FIFAWorldCup #Football #Soccer\n\nFacts: FIFA reports "+", ".join(SOURCES)+"\nContextual footage, not match broadcasts.\n"+ "\n".join(f"{c.get('author','Pexels creator')} — {c['page']} — {c['license']} {c['license_url']}" for c in credits)
    if music_credit:description+="\nMusic: "+music_credit["author"]+" — "+music_credit["title"]+" — "+music_credit["license_url"]
    (OUT/"DESCRIPTION.txt").write_text("16 STADIUMS, 3 COUNTRIES | World Cup 2026\n\n"+description)
    run("-ss","1","-i",video,"-frames:v","1","-q:v","2",OUT/"THUMBNAIL.jpg")
    # Final-video frames, for review.
    contact=Image.new("RGB",(1080,384));cursor=0
    for i,(_,n) in enumerate(voices):
        f=WORK/f"qc{i}.jpg";run("-ss",str((cursor+n/2)/30),"-i",video,"-frames:v","1","-vf","scale=216:384",f);cursor+=n
        with Image.open(f) as im:contact.paste(im,(i*216,0))
    contact.save(OUT/"contact.jpg",quality=95)
    print(report,flush=True)
if __name__=="__main__":asyncio.run(main())
